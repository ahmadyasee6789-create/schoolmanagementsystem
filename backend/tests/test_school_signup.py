"""Public organization signup remains disabled, including legacy payloads."""
import os
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers import auth

class SignupDisabledTests(unittest.TestCase):
    def test_all_signup_payloads_are_denied_without_database_or_redis(self):
        app = FastAPI()
        app.include_router(auth.router)
        def forbidden_db():
            raise AssertionError('Disabled signup must not access the database')
        app.dependency_overrides[auth.get_db] = forbidden_db
        with TestClient(app) as client, patch.dict(os.environ, {'PUBLIC_SCHOOL_SIGNUP_ENABLED': 'true'}):
            for payload in ({}, dict(full_name='Admin', email='admin@example.com', password='StrongPassword123', organization_name='School')):
                self.assertEqual(client.post('/auth/signup', json=payload).status_code, 403)
            self.assertFalse(client.get('/auth/signup-policy').json()['enabled'])
