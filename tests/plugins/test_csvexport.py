from unittest.mock import patch, call

from PIL import Image
from binder.plugins.views.csvexport import ExcelFileAdapter
from os import urandom
from tempfile import NamedTemporaryFile
import io

from django.http import QueryDict
from django.test import TestCase, Client
from django.core.files import File
from django.contrib.auth.models import User

from binder.plugins.views.csvexport import CsvFileAdapter
from binder.router import Router
from binder.views import ModelView
from ..testapp.models import Picture, Animal, Caretaker
from ..testapp.views import PictureView
import csv
import openpyxl

class CsvExportTest(TestCase):

	@staticmethod
	def image(width, height):
		return Image.frombytes('RGB', (width, height), urandom(width * height * 3))

	@staticmethod
	def temp_imagefile(width, height, format):
		i = CsvExportTest.image(width, height)
		f = NamedTemporaryFile(suffix='.jpg')
		i.save(f, format)
		f.seek(0)
		return f

	def setUp(self):
		animal = Animal(name='test')
		animal.save()

		self.pictures = []

		for i in range(3):
			picture = Picture(animal=animal)
			file = CsvExportTest.temp_imagefile(50, 50, 'jpeg')
			picture.file.save('picture.jpg', File(file), save=False)
			picture.original_file.save('picture_copy.jpg', File(file), save=False)
			picture.save()
			self.pictures.append(picture)

		u = User(username='testuser', is_active=True, is_superuser=True)
		u.set_password('test')
		u.save()
		self.client = Client()
		r = self.client.login(username='testuser', password='test')
		self.assertTrue(r)

	def test_csv_download(self):
		response = self.client.get('/picture/download_csv/')
		self.assertEqual(200, response.status_code)
		response_data = csv.reader(io.StringIO(response.content.decode("utf-8")))

		data = list(response_data)

		# First line needs to be the header
		self.assertEqual(data[0], ['picture identifier', 'animal identifier', 'squared picture identifier'])

		# All other data needs to be ordered using the default ordering (by id, asc)
		self.assertEqual(data[1], [str(self.pictures[0].id), str(self.pictures[0].animal_id), str(self.pictures[0].id ** 2)])
		self.assertEqual(data[2], [str(self.pictures[1].id), str(self.pictures[1].animal_id), str(self.pictures[1].id ** 2)])
		self.assertEqual(data[3], [str(self.pictures[2].id), str(self.pictures[2].animal_id), str(self.pictures[2].id ** 2)])


	def test_excel_download(self):
		response = self.client.get('/picture/download_excel/')

		with NamedTemporaryFile(suffix='.xlsx') as tmp:
			with open(tmp.name, 'wb') as write_tmp:
				write_tmp.write(response.content)
				write_tmp.flush()

			wb = openpyxl.load_workbook(tmp.name)
			self.assertEqual(1, len(wb._sheets))
			sheet = wb._sheets[0]

			_values = list(sheet.values)

			# First line needs to be the header
			self.assertEqual(list(_values[0]), ['picture identifier', 'animal identifier', 'squared picture identifier'])

			# All other data needs to be ordered using the default ordering (by id, asc)
			self.assertEqual(list(_values[1]),
							 [self.pictures[0].id, str(self.pictures[0].animal_id), (self.pictures[0].id ** 2)])
			self.assertEqual(list(_values[2]),
							 [self.pictures[1].id, str(self.pictures[1].animal_id), (self.pictures[1].id ** 2)])
			self.assertEqual(list(_values[3]),
							 [self.pictures[2].id, str(self.pictures[2].animal_id), (self.pictures[2].id ** 2)])


		self.assertEqual(200, response.status_code)

	def test_context_aware_downloader_default_csv(self):
		response = self.client.get('/picture/download/')
		self.assertEqual(200, response.status_code)
		response_data = csv.reader(io.StringIO(response.content.decode("utf-8")))

		data = list(response_data)

		# First line needs to be the header
		self.assertEqual(data[0], ['picture identifier', 'animal identifier', 'squared picture identifier'])

		# All other data needs to be ordered using the default ordering (by id, asc)
		self.assertEqual(data[1], [str(self.pictures[0].id), str(self.pictures[0].animal_id), str(self.pictures[0].id ** 2)])
		self.assertEqual(data[2], [str(self.pictures[1].id), str(self.pictures[1].animal_id), str(self.pictures[1].id ** 2)])
		self.assertEqual(data[3], [str(self.pictures[2].id), str(self.pictures[2].animal_id), str(self.pictures[2].id ** 2)])

	def test_download_extra_params(self):
		caretaker_1 = Caretaker(name='Foo')
		caretaker_1.save()
		caretaker_2 = Caretaker(name='Bar')
		caretaker_2.save()
		caretaker_3 = Caretaker(name='Baz')
		caretaker_3.save()

		response = self.client.get('/caretaker/download/')
		self.assertEqual(200, response.status_code)
		response_data = csv.reader(io.StringIO(response.content.decode("utf-8")))

		data = list(response_data)

		# First line needs to be the header
		self.assertEqual(data[0], ['ID', 'Name', 'Scary'])

		# All other data needs to be ordered using the default ordering (by id, asc)
		self.assertEqual(data[1], [str(caretaker_1.id), 'Foo', 'boo! Foo'])
		self.assertEqual(data[2], [str(caretaker_2.id), 'Bar', 'boo! Bar'])
		self.assertEqual(data[3], [str(caretaker_3.id), 'Baz', 'boo! Baz'])

	def test_context_aware_download_xlsx(self):
		response = self.client.get('/picture/download/?response_type=xlsx')
		self.assertEqual(200, response.status_code)

		with NamedTemporaryFile(suffix='.xlsx') as tmp:
			with open(tmp.name, 'wb') as write_tmp:
				write_tmp.write(response.content)
				write_tmp.flush()

			wb = openpyxl.load_workbook(tmp.name)
			sheet = wb._sheets[0]

			_values = list(sheet.values)

			# First line needs to be the header
			self.assertEqual(list(_values[0]), ['picture identifier', 'animal identifier', 'squared picture identifier'])

			# All other data needs to be ordered using the default ordering (by id, asc)
			self.assertEqual(list(_values[1]),
							 [self.pictures[0].id, str(self.pictures[0].animal_id), (self.pictures[0].id ** 2)])
			self.assertEqual(list(_values[2]),
							 [self.pictures[1].id, str(self.pictures[1].animal_id), (self.pictures[1].id ** 2)])
			self.assertEqual(list(_values[3]),
							 [self.pictures[2].id, str(self.pictures[2].animal_id), (self.pictures[2].id ** 2)])

	def test_csv_export_custom_limit(self):
		old_limit = PictureView.csv_settings.limit;
		PictureView.csv_settings.limit = 1

		response = self.client.get('/picture/download/')
		self.assertEqual(200, response.status_code)
		response_data = csv.reader(io.StringIO(response.content.decode("utf-8")))

		# Header
		self.assertEqual(next(response_data), ['picture identifier', 'animal identifier', 'squared picture identifier'])
		# 1 REcord
		self.assertIsNotNone(next(response_data))

		# EOF
		with self.assertRaises(StopIteration):
			self.assertIsNone(next(response_data))

		###### Limit 2
		PictureView.csv_settings.limit = 2
		response = self.client.get('/picture/download/')
		self.assertEqual(200, response.status_code)
		response_data = csv.reader(io.StringIO(response.content.decode("utf-8")))

		# Header
		self.assertEqual(next(response_data), ['picture identifier', 'animal identifier', 'squared picture identifier'])
		# 1 REcord
		self.assertIsNotNone(next(response_data))
		# 2 Records
		self.assertIsNotNone(next(response_data))
		# EOF
		with self.assertRaises(StopIteration):
			self.assertIsNone(next(response_data))

		PictureView.csv_settings.limit = old_limit;

	def test_csv_settings_limit_none_working(self):
		# Limit None should download everything

		old_limit = PictureView.csv_settings.limit;
		PictureView.csv_settings.limit = None
		response = self.client.get('/picture/download/')
		self.assertEqual(200, response.status_code)
		response_data = csv.reader(io.StringIO(response.content.decode("utf-8")))

		# Header
		self.assertEqual(next(response_data), ['picture identifier', 'animal identifier', 'squared picture identifier'])
		# 3 REcords, everything we have in the database
		self.assertIsNotNone(next(response_data))
		self.assertIsNotNone(next(response_data))
		self.assertIsNotNone(next(response_data))

		# EOF
		with self.assertRaises(StopIteration):
			self.assertIsNone(next(response_data))

		PictureView.csv_settings.limit = old_limit;

class TestExcelFileAdapter(TestCase):
    def test_one_sheet_after_init(self):
        file_adapter = ExcelFileAdapter(None)
        self.assertEqual(len(file_adapter.work_book.worksheets), 1)


class ProgressReporterTest(TestCase):
	def setUp(self):
		router  = Router()
		router.register(ModelView)
		self.view = PictureView()
		self.view.router = router

		animal = Animal(name='test')
		animal.save()

		for i in range(3):
			picture = Picture(animal=animal)
			file = CsvExportTest.temp_imagefile(50, 50, 'jpeg')
			picture.file.save('picture.jpg', File(file), save=False)
			picture.original_file.save('picture_copy.jpg', File(file), save=False)
			picture.save()



		user = User.objects.create(username='test')

		class RequestAdapter:
			def __init__(self):
				self.GET = QueryDict(mutable=True)
				self.POST = QueryDict()
				self.user = user
				self.request_id = 'blaat'


		self.request = RequestAdapter()
		self.file_adapter = CsvFileAdapter(self.request)


	@patch('binder.plugins.progress_reporter.ProgressReporterInterface')
	def test_progress_reporter(self, progress_reporter_mock):
		self.view.csv_settings.page_size = 1
		self.view._generate_csv_file(request=self.request, file_adapter=self.file_adapter,
								progress_reporter=progress_reporter_mock)
		progress_reporter_mock.report.assert_has_calls([call(0.33), call(0.67)])
		progress_reporter_mock.report_finished.assert_called_with()

	@patch('binder.plugins.progress_reporter.ProgressReporterInterface')
	def test_progress_page_size(self, progress_reporter_mock):
		# Page size = 2. So we get 2 chunks, so Only one call at 50%
		self.view.csv_settings.page_size = 2
		self.view._generate_csv_file(request=self.request, file_adapter=self.file_adapter,
								progress_reporter=progress_reporter_mock)
		progress_reporter_mock.report.assert_called_once_with(0.5)
		progress_reporter_mock.report_finished.assert_called_with()
