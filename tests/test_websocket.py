from django.test import TestCase, Client
from django.contrib.auth.models import User
from unittest import mock
from binder.views import JsonResponse
from binder.websocket import shared_connection, trigger
from .testapp.urls import room_controller
from .testapp.models import Animal, Costume
import requests
import json
import threading
from django.test import override_settings


class MockUser:
	def __init__(self, costumes):
		self.costumes = costumes


def mock_post_high_templar(*args, **kwargs):
	return JsonResponse({'ok': True})


class WebsocketTest(TestCase):
	def setUp(self):
		super().setUp()
		u = User(username='testuser', is_active=True, is_superuser=True)
		u.set_password('test')
		u.save()
		self.client = Client()
		r = self.client.login(username='testuser', password='test')
		self.assertTrue(r)

	def test_room_controller_list_rooms_for_user(self):
		allowed_rooms = [
			{
				'zoo': 'all',
			},
			{
				'costume': 1337,
			},
			{
				'costume': 1338,
			}
		]

		user = MockUser([1337, 1338])

		rooms = room_controller.list_rooms_for_user(user)
		self.assertCountEqual(allowed_rooms, rooms)

	@mock.patch('requests.post', side_effect=mock_post_high_templar)
	@override_settings(HIGH_TEMPLAR_URL="http://localhost:8002")
	def test_post_save_trigger(self, mock):
		doggo = Animal(name='Woofer')
		doggo.save()

		costume = Costume(nickname='Gnarls Barker', description='Foo Bark', animal=doggo)
		costume.save()
		self.assertEqual(1, requests.post.call_count)
		mock.assert_called_with('http://localhost:8002/trigger/', data=json.dumps({
				'data': {'id': doggo.id},
				'rooms': [{'costume': doggo.id}]
			}))

	def test_post_succeeds_when_trigger_fails(self):
		doggo = Animal(name='Woofer')
		doggo.save()

		costume = Costume(nickname='Gnarls Barker', description='Foo Bark', animal=doggo)
		costume.save()

		self.assertIsNotNone(costume.pk)


class TriggerConnectionCloseTest(TestCase):
	@override_settings(
		HIGH_TEMPLAR={
			'rabbitmq': {
				'host': 'localhost',
				'username': 'guest',
				'password': 'guest'
			}
		}
	)
	@mock.patch('pika.BlockingConnection')
	def test_trigger_calls_connection_close(self, mock_connection_class):
		mock_connection = mock_connection_class.return_value
		mock_connection.is_closed = False

		data = {'id': 123}
		rooms = [{'costume': 123}]

		trigger(data, rooms)

		mock_connection.close.assert_called_once()


@override_settings(HIGH_TEMPLAR={'rabbitmq': {'host': 'localhost', 'username': 'guest', 'password': 'guest'}})
@mock.patch('pika.BlockingConnection')
class SharedConnectionTest(TestCase):
	def setUp(self):
		super().setUp()
		self.connections = []

	def connect(self, *args, **kwargs):
		connection = mock.Mock(is_closed=False)
		self.connections.append(connection)
		return connection

	def assert_connections(self, *published):
		"""Check the number of messages sent over each connection, and that each was closed once."""
		self.assertEqual(list(published), [c.channel.return_value.basic_publish.call_count for c in self.connections])
		for connection in self.connections:
			connection.close.assert_called_once_with()

	def test_triggers_in_block_use_one_connection(self, connection_class):
		connection_class.side_effect = self.connect

		with shared_connection():
			trigger({'id': 1}, [{'costume': 1}])
			trigger({'id': 2}, [{'costume': 2}])
			self.connections[0].close.assert_not_called()

		self.assert_connections(2)
		self.assertEqual([
			mock.call('hightemplar', routing_key='*', body=json.dumps({'data': {'id': i}, 'rooms': [{'costume': i}]}))
			for i in (1, 2)
		], self.connections[0].channel.return_value.basic_publish.call_args_list)

	def test_triggers_outside_block_use_their_own_connection(self, connection_class):
		connection_class.side_effect = self.connect

		trigger({'id': 1}, [{'costume': 1}])
		with shared_connection():
			trigger({'id': 2}, [{'costume': 2}])
		trigger({'id': 3}, [{'costume': 3}])

		self.assert_connections(1, 1, 1)

	def test_nested_block_leaves_connection_open(self, connection_class):
		connection_class.side_effect = self.connect

		with shared_connection():
			with shared_connection():
				trigger({'id': 1}, [{'costume': 1}])
			self.connections[0].close.assert_not_called()
			trigger({'id': 2}, [{'costume': 2}])

		self.assert_connections(2)

	def test_connection_is_closed_and_forgotten_after_an_error(self, connection_class):
		connection_class.side_effect = self.connect

		with self.assertRaises(ValueError):
			with shared_connection():
				raise ValueError()
		trigger({'id': 1}, [{'costume': 1}])

		self.assert_connections(0, 1)

	def test_connection_is_closed_when_opening_the_channel_fails(self, connection_class):
		connection = connection_class.return_value
		connection.is_closed = False
		connection.channel.side_effect = ValueError()

		with self.assertRaises(ValueError):
			trigger({'id': 1}, [{'costume': 1}])

		connection.close.assert_called_once_with()

	def test_connection_closed_by_the_server_is_not_closed_again(self, connection_class):
		connection = connection_class.return_value
		connection.is_closed = False

		with shared_connection():
			connection.is_closed = True

		connection.close.assert_not_called()

	def test_connection_is_not_shared_with_other_threads(self, connection_class):
		connection_class.side_effect = self.connect

		with shared_connection():
			thread = threading.Thread(target=trigger, args=({'id': 1}, [{'costume': 1}]))
			thread.start()
			thread.join()
			trigger({'id': 2}, [{'costume': 2}])
			trigger({'id': 3}, [{'costume': 3}])

		self.assert_connections(2, 1)

	@override_settings(HIGH_TEMPLAR={}, HIGH_TEMPLAR_URL='http://localhost:8002')
	@mock.patch('requests.post')
	def test_block_without_rabbitmq(self, post, connection_class):
		with shared_connection():
			trigger({'id': 1}, [{'costume': 1}])

		connection_class.assert_not_called()
		post.assert_called_once()
