import threading
from contextlib import contextmanager

from django.conf import settings

from .json import jsondumps
import requests
from requests.exceptions import RequestException


class RoomController(object):
    def __init__(self):
        self.room_listings = []

    def register(self, superclass):
        for view in superclass.__subclasses__():
            if view.register_for_model and view.model is not None:
                listing = getattr(view, 'get_rooms_for_user', None)

                if listing and callable(listing):
                    self.room_listings.append(listing)

            self.register(view)

        return self

    def list_rooms_for_user(self, user):
        rooms = []

        for listing in self.room_listings:
            rooms += listing(user)

        return rooms


_shared = threading.local()


@contextmanager
def shared_connection():
    """
    Let every trigger() inside this block use the same RabbitMQ connection, instead of opening one each.

    Only shared within the current thread (or greenlet, when gevent has patched threading), because
    pika connections are not thread-safe.
    """
    if 'rabbitmq' not in getattr(settings, 'HIGH_TEMPLAR', {}):
        yield None
        return

    if getattr(_shared, 'channel', None) is not None:
        yield _shared.channel
        return

    import pika
    config = settings.HIGH_TEMPLAR['rabbitmq']
    connection = pika.BlockingConnection(parameters=pika.ConnectionParameters(
        config['host'],
        credentials=pika.PlainCredentials(config['username'], config['password']),
    ))
    try:
        _shared.channel = connection.channel()
        yield _shared.channel
    finally:
        _shared.channel = None
        if not connection.is_closed:
            connection.close()


def trigger(data, rooms):
    if 'rabbitmq' in getattr(settings, 'HIGH_TEMPLAR', {}):
        with shared_connection() as channel:
            channel.basic_publish('hightemplar', routing_key='*', body=jsondumps({
                'data': data,
                'rooms': rooms,
            }))
    if getattr(settings, 'HIGH_TEMPLAR_URL', None):
        url = getattr(settings, 'HIGH_TEMPLAR_URL')
        try:
            requests.post('{}/trigger/'.format(url), data=jsondumps({
                'data': data,
                'rooms': rooms,
            }))
        except RequestException:
            pass
