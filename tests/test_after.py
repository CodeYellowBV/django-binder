import os
import unittest

from datetime import date
from django.contrib.auth.models import User
from django.test import TestCase

from binder.json import jsonloads

from .testapp.models import Animal, ContactPerson, ContactPersonRating, Zoo


class TestAfter(TestCase):

	def setUp(self):
		self.mapping = {}

		zoo1 = Zoo.objects.create(name='Zoo 2')
		self.mapping[Animal.objects.create(name='Animal F', zoo=zoo1, birth_date='1997-03-19').id] = 'f'
		self.mapping[Animal.objects.create(name='Animal E', zoo=zoo1).id] = 'e'
		self.mapping[Animal.objects.create(name='Animal D', zoo=zoo1).id] = 'd'

		zoo2 = Zoo.objects.create(name='Zoo 1')
		self.mapping[Animal.objects.create(name='Animal C', zoo=zoo2, birth_date='2000-08-05').id] = 'c'
		self.mapping[Animal.objects.create(name='Animal B', zoo=zoo2).id] = 'b'
		self.mapping[Animal.objects.create(name='Animal A', zoo=zoo2).id] = 'a'

		user = User(username='testuser', is_active=True, is_superuser=True)
		user.set_password('test')
		user.save()
		self.assertTrue(self.client.login(username='testuser', password='test'))

	def get(self, *ordering, after=None):
		params = {}
		if ordering:
			params['order_by'] = ','.join(ordering)
		if after is not None:
			params['after'] = next(
				pk
				for pk, char in self.mapping.items()
				if char == after
			)

		res = self.client.get('/animal/', params)
		self.assertEqual(res.status_code, 200)
		res = jsonloads(res.content)

		return ''.join(self.mapping[obj['id']] for obj in res['data'])

	def test_default(self):
		self.assertEqual(self.get(), 'fedcba')
		self.assertEqual(self.get(after='d'), 'cba')

	def test_ordered(self):
		self.assertEqual(self.get('name'), 'abcdef')
		self.assertEqual(self.get('name', after='c'), 'def')

	def test_ordered_relation(self):
		self.assertEqual(self.get('zoo,name'), 'defabc')
		self.assertEqual(self.get('zoo,name', after='f'), 'abc')

	def test_ordered_reverse(self):
		self.assertEqual(self.get('-name'), 'fedcba')
		self.assertEqual(self.get('-name', after='d'), 'cba')

	def test_ordered_relation_field(self):
		self.assertEqual(self.get('zoo.name'), 'cbafed')
		self.assertEqual(self.get('zoo.name', after='a'), 'fed')

	def test_ordered_with_null(self):
		if os.environ.get('BINDER_TEST_MYSQL', '0') != '0':
			# In MySQL null is considered to be the lowest possible value for ordering
			self.assertEqual(self.get('birth_date'), 'edbafc')
			self.assertEqual(self.get('birth_date', after='f'), 'c')
			self.assertEqual(self.get('birth_date', after='e'), 'dbafc')
		else:
			# In other databases null is considered to be the highest possible value for ordering
			self.assertEqual(self.get('birth_date'), 'fcedba')
			self.assertEqual(self.get('birth_date', after='f'), 'cedba')
			self.assertEqual(self.get('birth_date', after='e'), 'dba')

	def test_ordered_with_null_reversed(self):
		if os.environ.get('BINDER_TEST_MYSQL', '0') != '0':
			# In MySQL null is considered to be the lowest possible value for ordering
			self.assertEqual(self.get('-birth_date'), 'cfedba')
			self.assertEqual(self.get('-birth_date', after='c'), 'fedba')
			self.assertEqual(self.get('-birth_date', after='b'), 'a')
		else:
			# In other databases null is considered to be the highest possible value for ordering
			self.assertEqual(self.get('-birth_date'), 'edbacf')
			self.assertEqual(self.get('-birth_date', after='c'), 'f')
			self.assertEqual(self.get('-birth_date', after='b'), 'acf')

	def test_after_with_nullable_foreign_key(self):
		"""
		There was a bug that if you filtered on a nullable relation, and the relation was not set for the after,
		then it would crash. Here we test that this doesn't happen again
		"""

		first_animal = Animal.objects.all()[0]
		first_animal.zoo = None
		first_animal.save()

		self.get('-zoo.name', after=self.mapping[first_animal.pk])

	def test_after_with_nullable_foreign_key_and_nulls_first(self):
		"""
		There was a bug that if you filtered on a nullable relation, and the relation was not set for the after,
		then it would crash. Here we test that this doesn't happen again
		"""

		first_animal = Animal.objects.all()[0]
		first_animal.zoo = None
		first_animal.save()

		self.get('-zoo.name__nulls_first', after=self.mapping[first_animal.pk])

class TestWithNonIntegerPrimaryKey(TestCase):

	def setUp(self):
		ContactPerson.objects.create(name='f')
		ContactPerson.objects.create(name='e')
		ContactPerson.objects.create(name='d')
		ContactPerson.objects.create(name='c')
		ContactPerson.objects.create(name='b')
		ContactPerson.objects.create(name='a')

		user = User(username='testuser', is_active=True, is_superuser=True)
		user.set_password('test')
		user.save()
		self.assertTrue(self.client.login(username='testuser', password='test'))

	def get(self, *ordering, after=None):
		params = {}
		if ordering:
			params['order_by'] = ','.join(ordering)
		if after is not None:
			params['after'] = after

		res = self.client.get('/contact_person/', params)
		self.assertEqual(res.status_code, 200)
		res = jsonloads(res.content)

		return ''.join(obj['name'] for obj in res['data'])

	def test_default(self):
		self.assertEqual(self.get(), 'abcdef')
		self.assertEqual(self.get(after='d'), 'ef')

	def test_ordered(self):
		self.assertEqual(self.get('created_at'), 'fedcba')
		self.assertEqual(self.get('created_at', after='c'), 'ba')

@unittest.skipIf(
    'DJANGO_VERSION' in os.environ and tuple(map(int, os.environ['DJANGO_VERSION'].split('.'))) < (5, 2, 0),
    'Only available from Django >= 5.2'
)
class TestWithCompositePrimaryKey(TestCase):

	def setUp(self):
		pietje = ContactPerson.objects.create(name='Pietje')
		jantje = ContactPerson.objects.create(name='Jantje')
		ContactPersonRating.objects.create(contact_person=pietje, date=date(2026, 1, 1), rating=5)
		ContactPersonRating.objects.create(contact_person=pietje, date=date(2026, 2, 2), rating=4)
		ContactPersonRating.objects.create(contact_person=pietje, date=date(2026, 3, 3), rating=6)
		ContactPersonRating.objects.create(contact_person=jantje, date=date(2026, 1, 1), rating=9)
		ContactPersonRating.objects.create(contact_person=jantje, date=date(2026, 2, 2), rating=8)
		ContactPersonRating.objects.create(contact_person=jantje, date=date(2026, 3, 3), rating=7)

		user = User(username='testuser', is_active=True, is_superuser=True)
		user.set_password('test')
		user.save()
		self.assertTrue(self.client.login(username='testuser', password='test'))

	def get(self, *ordering, after=None):
		params = {}
		if ordering:
			params['order_by'] = ','.join(ordering)
		if after is not None:
			params['after'] = after

		res = self.client.get('/contact_person_rating/', params)
		self.assertEqual(res.status_code, 200)
		res = jsonloads(res.content)

		return ''.join(str(obj['rating']) for obj in res['data'])

	def test_default(self):
		self.assertEqual(self.get(), '987546')
		self.assertEqual(self.get(after='Pietje:2026-01-01'), '46')

	def test_ordered(self):
		self.assertEqual(self.get('rating'), '456789')
		self.assertEqual(self.get('rating', after='Pietje:2026-01-01'), '6789')

	def test_related_ordered(self):
		self.assertEqual(self.get('contact_person.created_at'), '546987')
		self.assertEqual(self.get('contact_person.created_at', after='Pietje:2026-01-01'), '46987')
