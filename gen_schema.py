import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from drf_spectacular.generators import SchemaGenerator
import json

generator = SchemaGenerator(title="Pet API", version="1.0.0")
schema = generator.get_schema()

with open('openapi.json', 'w') as f:
    json.dump(schema, f)


