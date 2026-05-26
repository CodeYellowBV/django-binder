import os
import unittest

from binder.exceptions import BinderNotFound
from binder.json import jsondumps, jsonloads
from binder.models import BinderModel
from binder.router import Router, Route, detail_route
from binder.views import ModelView

from datetime import date
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls.base import is_valid_path, clear_url_caches
from django.urls import re_path, include

from . import urls_module

from .testapp.models import ContactPerson, ContactPersonRating, Country


# Two unique local models, to use for view registration
class FooModel(BinderModel):
	class Meta(BinderModel.Meta):
		app_label = 'test'
class BarModel(BinderModel):
	class Meta(BinderModel.Meta):
		app_label = 'test'


class RouterTest(TestCase):
	def tearDown(self):
		# Without this, tests can influence one another!
		clear_url_caches()


	def test_double_model_registration_triggers_error(self):
		class ParentView(ModelView):
			pass

		class FooView1(ParentView):
			model = FooModel

		class FooView2(ParentView):
			model = FooModel

		with self.assertRaises(ValueError):
			Router().register(ParentView)


	def test_double_route_registration_triggers_error(self):
		class ParentView(ModelView):
			pass

		class FooView(ParentView):
			model = FooModel
			route = 'myroute'

		class BarView(ParentView):
			model = BarModel
			route = 'myroute'

		with self.assertRaises(ValueError):
			Router().register(ParentView)


	def test_register_adds_default_routes_from_modelname(self):
		class ParentView(ModelView):
			pass

		class FooView(ParentView):
			model = FooModel

		class BarView(ParentView):
			model = BarModel

		r = Router()
		r.register(ParentView)
		urls_module.urlpatterns = [re_path(r'^', include(r.urls))]

		self.assertTrue(is_valid_path('/foo_model/', urls_module))
		self.assertTrue(is_valid_path('/foo_model/1/', urls_module))
		self.assertTrue(is_valid_path('/bar_model/12345/', urls_module))
		self.assertFalse(is_valid_path('/bar_model/lalala/', urls_module))
		self.assertFalse(is_valid_path('/another_model/', urls_module))


	def test_register_adds_custom_route_names(self):
		class ParentView(ModelView):
			pass

		class FooView(ParentView):
			model = FooModel
			route = 'foo'

		class BarView(ParentView):
			model = BarModel
			# Explicit Route objects should also be accepted
			route = Route('bar')

		r = Router()
		r.register(ParentView)
		urls_module.urlpatterns = [re_path(r'^', include(r.urls))]

		self.assertTrue(is_valid_path('/foo/', urls_module))
		self.assertTrue(is_valid_path('/foo/1/', urls_module))
		self.assertTrue(is_valid_path('/bar/12345/', urls_module))

		# Default named routes should not be there
		self.assertFalse(is_valid_path('/foo_model/1/', urls_module))
		self.assertFalse(is_valid_path('/bar_model/1/', urls_module))


	def test_register_obeys_custom_route_config(self):
		class ParentView(ModelView):
			pass

		class FooView(ParentView):
			model = FooModel
			route = Route('foo', list_endpoint=False)

		class BarView(ParentView):
			model = BarModel
			route = Route('bar', detail_endpoint=False)

		r = Router()
		r.register(ParentView)
		urls_module.urlpatterns = [re_path(r'^', include(r.urls))]

		self.assertFalse(is_valid_path('/foo/', urls_module))
		self.assertTrue(is_valid_path('/foo/1/', urls_module))

		self.assertTrue(is_valid_path('/bar/', urls_module))
		self.assertFalse(is_valid_path('/bar/1/', urls_module))


class TestFetchObj(TestCase):


	def test_get_obj_turns_pk_in_object(self):
		that = self

		country = Country.objects.create(name='foo')

		class RequestMock:
			method='GET'

		class Foo(ModelView):
			model = Country

			@detail_route('foo', methods=['GET'], fetch_obj=True, unauthenticated=True)
			def foo(self, request, obj):
				that.assertTrue(isinstance(obj, Country))
				that.assertEqual(country.pk, obj.pk)
				return jsondumps({})

		Foo().foo(RequestMock(), country.pk)

	def test_get_obj_turns_kwarg_pk_in_object(self):
		that = self

		country = Country.objects.create(name='foo')

		class RequestMock:
			method = 'GET'

		class Foo(ModelView):
			model = Country

			@detail_route('foo', methods=['GET'], fetch_obj=True, unauthenticated=True)
			def foo(self, request, obj):
				that.assertTrue(isinstance(obj, Country))
				that.assertEqual(country.pk, obj.pk)
				return jsondumps({})

		Foo().foo(RequestMock(), pk=country.pk)

	def test_get_obj_raises_binder_not_exists_error(self):
		class RequestMock:
			method='GET'

		class Foo(ModelView):
			model = Country

			@detail_route('foo', methods=['GET'], fetch_obj=True, unauthenticated=True)
			def foo(self, request, obj):
				return jsondumps({})

		with self.assertRaises(BinderNotFound):
			Foo().foo(RequestMock(), 5)

class TestWeirdPrimaryKeys(TestCase):

	WEIRD_PK = '"Such a... \\weird/annoying name!\''

	def setUp(self):
		u = User(username='testuser', is_active=True, is_superuser=True)
		u.set_password('test')
		u.save()
		self.assertTrue(self.client.login(username='testuser', password='test'))
		ContactPerson.objects.create(name=self.WEIRD_PK)

	def test_detail_route(self):
		response = self.client.get(f'/contact_person/{self.WEIRD_PK}/upper-name/')
		self.assertEqual(response.status_code, 200)
		self.assertEqual('"SUCH A... \\WEIRD/ANNOYING NAME!\'', response.content.decode('utf-8'))

	def test_list_route(self):
		response = self.client.get('/contact_person/counter/')
		self.assertEqual(response.status_code, 200)
		self.assertEqual('1', response.content.decode('utf-8'))

	def test_detail_endpoint(self):
		response = self.client.get(f'/contact_person/{self.WEIRD_PK}/')
		self.assertEqual(response.status_code, 200)
		self.assertEqual(self.WEIRD_PK, jsonloads(response.content)['data']['name'])

	def test_list_endpoint(self):
		response = self.client.get(f'/contact_person/')
		self.assertEqual(response.status_code, 200)
		self.assertEqual(self.WEIRD_PK, jsonloads(response.content)['data'][0]['name'])

@unittest.skipIf(
    'DJANGO_VERSION' in os.environ and tuple(map(int, os.environ['DJANGO_VERSION'].split('.'))) < (5, 2, 0),
    'Only available from Django >= 5.2'
)
class TestCompositePrimaryKeys(TestCase):

	COMPOSITE_PK = 'Jantje:2026-06-06'

	def setUp(self):
		u = User(username='testuser', is_active=True, is_superuser=True)
		u.set_password('test')
		u.save()
		self.assertTrue(self.client.login(username='testuser', password='test'))
		contact_person = ContactPerson.objects.create(name='Jantje')
		ContactPersonRating.objects.create(contact_person=contact_person, date=date(2026, 6, 6), rating=7)

	def test_detail_route(self):
		response = self.client.get(f'/contact_person_rating/{self.COMPOSITE_PK}/double-rating/')
		self.assertEqual(response.status_code, 200)
		self.assertEqual('14', response.content.decode('utf-8'))

	def test_list_route(self):
		response = self.client.get('/contact_person_rating/total-rating/')
		self.assertEqual(response.status_code, 200)
		self.assertEqual('7', response.content.decode('utf-8'))

	def test_detail_endpoint(self):
		response = self.client.get(f'/contact_person_rating/{self.COMPOSITE_PK}/')
		self.assertEqual(response.status_code, 200)
		self.assertEqual('2026-06-06', jsonloads(response.content)['data']['date'])

	def test_list_endpoint(self):
		response = self.client.get(f'/contact_person_rating/')
		self.assertEqual(response.status_code, 200)
		self.assertEqual('Jantje', jsonloads(response.content)['data'][0]['contact_person'])
