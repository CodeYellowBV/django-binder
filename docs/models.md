# Using models

## Extra fields

Binder provides some extra fields you can use for your models.

- `UpperCaseCharField`
- `LowerCaseCharField`

```python
from binder.models import BinderModel, UpperCaseCharField

class Animal(BinderModel):
	name = UpperCaseCharField()
```

### BinderFileField / BinderImageField


When a model has a file attached to it, the url normally becomes something like this:

`/api/some_model/123/some_file/`

In this case, the frontend has to hit the file endpoint to know if the file has changes. When using BinderFileField / BinderImageField, the url will contain extra info encoded in the url:

`/api/some_model/123/some_file/?h=0759a35e9983833ce52fe433d2326addf400f344&content_type=image/jpeg&filename=sample.pdf`

| key | description |
| - | - |
| `h` | The sha1 of the file. You can use this to check if the file has changed. |
| `content_type` | The content type of the file. |
| `filename` |  The name of the file. This can be used for the `download` attribute of an anchor. |

You can upgrade from default Django FileField / ImageField as follows:

```
# FileField
picture = models.FileField(blank=True, null=True) # Old
picture = BinderFileField(blank=True, null=True) # New

# ImageField
picture = models.ImageField(blank=True, null=True) # Old
picture = BinderImageField(blank=True, null=True) # New
```

Then, run `manage.py makemigrations` to add the required migrations.

---
> **_IMPORTANT:_** If you upgrade from an older BinderFileField to one that also includes filename, you unfortunately need to manually change your old migration file before you run makemigrations:

```
migrations.AlterField(
    ...
    # Old: without specifying `max_length=200`
    # field=binder.models.BinderImageField(blank=True, upload_to='document/file/%Y/%m/%d/'),

    # Manual change: add `max_length=200`
    field=binder.models.BinderImageField(blank=True, upload_to='document/file/%Y/%m/%d/', max_length=200),
)
```
When manually changed, Django will then correctly make new migration files.

---

#### Extra options

* `allowed_extensions` (default: `None`): limits the file extensions that can be uploaded
* `serve_directly` (default: `False`): delegates file serving to the web server (e.g. nginx)
  * Requires configuration of `INTERNAL_MEDIA_HEADER` and `INTERNAL_MEDIA_LOCATION` in `settings.py`

## Enums

Binder makes it easy to use enums.

TODO: what exactly is the advantage of this over using `choices` directly?

```python
from binder.models import BinderModel, ChoiceEnum

class Animal(BinderModel):
	GENDER = ChoiceEnum('male', 'female')

	gender = models.CharField(max_length=6, choices=GENDER.choices())
```

## History

Binder can keep track of all mutations in a model.
Enabling this is very easy;

```python
from binder.models import BinderModel

class Animal(BinderModel):
	...

	class Binder:
		history = True
```

You can also exclude specific fields from history tracking by setting `exclude_history_fields`:

```python
from binder.models import BinderModel

class Animal(BinderModel):
	name = models.TextField()
	secret_notes = models.TextField()  # This field won't be tracked

	class Binder:
		history = True
		exclude_history_fields = ['secret_notes']
```

You can also include reverse relations in history tracking by setting `include_reverse_relations`. This is useful if you want to track when related objects are created or deleted on the parent model.

```python
class Zoo(BinderModel):
	# ...

	class Binder:
		history = True
		include_reverse_relations = ['animals']

class Animal(BinderModel):
	zoo = models.ForeignKey(Zoo, related_name='animals', on_delete=models.CASCADE)

	# History on the child model is not required for this to work
```

Saving the model will result in one changeset. With a changeset, the user that changed it and datetime is saved.

A changeset contains changes for each field that has been changed to a new value. For each change, you can see the old value and the new value.

Saving a new model also results in a changeset. It is possible to detect if a model is new by searching for the `id` column where the old value is `null`.

### Viewing the history

There are two ways to view the history; through the database, and via a built-in API endpoint.

Via the database, you can use the table `binder_changeset` to find a changeset you want to check. Note the ID, and open the `binder_change` table to view the exact changes.

To view the history through an API endpoint, add the following to your `urls.py`;

```python
import binder.views

urlpatterns = [
	url(r'^history/$',, binder.views.debug_changesets_24h, name='history'),
]
```

TODO: verify if this actually works.

Also make sure that `ENABLE_DEBUG_ENDPOINTS = True` in your `settings.py`.

### Showing display names for foreign keys

By default, whenever a foreign key field is changed (reassigned), the old ID and the new ID are shown in the history.

If you want to show something else (e.g. the name instead of the ID),

you need to override the `format_instance_for_history` method on the target model, for instance if your target model is `ContactPerson`:

```python
@classmethod
def format_instance_for_history(cls, pk):
	try:
		return ContactPerson.objects.get(pk=pk).name
	except:
		return 'deleted? ' + str(pk)
```

## Non-integer primary keys
If you use non-integer primary keys, you can override the `pk_regex` (default `[0-9]`)
to make sure the router accepts them. For instance:
```python
class ContactPerson(BinderModel):
	name = models.CharField(primary_key=True, max_length=50)

	pk_regex = '.*'
```
This `pk_regex` determines what the router & view will consider to be a valid primary key.

The default `pk_regex` only allows integer IDs, which makes sense for models that use an integer primary key,
which are nearly all our models.
- This would allow users to use the `/api/model/123/` endpoint to query model details,
but not `/api/model/abc/`.
- Likewise, it allows users to use `/api/model/123/detail-route`,
but not `/api/model/abc/detail-route`.

When you use a model with a non-integer primary key, you may need to override this regex.
**If you don't, the model detail endpoint and the detail route endpoints will be inaccessible.**

For instance, if you use a string primary key, you could change this regex to e.g. `[a-zA-Z]+`,
which would allow users to query their details from `/api/model/abc`.
If you want to go wild, you could even use `.+`, which matches nearly any string,
including strings that contain slashes, whitespaces and dots.
(A few binder unit tests use such cursed primary keys.)

### Composite primary keys
If you use composite primary keys, the `pk_regex` should be a *list* of strings rather than just a string.
For instance, if the composite primary key consists of a `string` and a `date`, you could use
```python
pk_regex = ['[a-zA-Z]+', r'\b\d{4}-\d{2}-\d{2}\b']
```
Furthermore, you need to choose a `pk_regex_separator`, for instance `:`.
In this example, the router would accept primary keys like "knokko:2026-01-01".
To avoid ambiguity, the `pk_regex_separator` should be some string or character that
does *not* appear in any of the elements of the `pk_regex`.

Finally, when you use composite primary keys, there are a couple of things that Django might mess up.
For instance, using `.values_list('pk').distinct()` might not quite do what you expect.
For this reason, binder will not always chain `.distinct()` after PKs, which may give duplicate results in very niche cases.
