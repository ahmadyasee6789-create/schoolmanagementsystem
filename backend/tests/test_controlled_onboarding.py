"""Controlled onboarding using synthetic in-memory data only."""
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
import test_fee_integrity as fixture
from app.models.users import User, Invitation, Organization, OrganizationMember, SalesLead
from app.routers import auth, organizationInvite as invitations, school_requests, superadmin
from app.services.school_registration import require_request_access
from app.utils.hash import hash_password

class OnboardingTests(unittest.TestCase):
    def setUp(self):
        fixture.FeeIntegrityTests.setUp(self)
        self.actor.is_superadmin = True
        self.db.get(User, 1).is_superadmin = True
        self.db.commit()
        self.app = FastAPI()
        for module in (auth, invitations, school_requests, superadmin):
            self.app.include_router(module.router)
        self.app.dependency_overrides[auth.get_db] = lambda: self.db
        self.app.dependency_overrides[auth.get_identity] = lambda: self.actor
        self.app.dependency_overrides[require_request_access] = lambda: None
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)

    def request(self):
        return self.client.post('/school-requests', json=dict(school_name='Demo New School', contact_person='School Admin',
            email='newadmin@example.com', phone='+923001234567', city='Lahore', student_count=250, message='Demo please'))

    def test_public_signup_disabled_and_request_deduplicated_without_tenant(self):
        self.assertEqual(self.client.post('/auth/signup', json={}).status_code, 403)
        self.assertEqual(self.request().status_code, 202)
        self.assertEqual(self.request().status_code, 202)
        self.assertEqual(self.db.query(SalesLead).count(), 1)
        self.assertIsNone(self.db.query(SalesLead).one().tenant_id)
        self.assertEqual(self.db.query(Organization).count(), 2)

    def test_approval_creation_and_secure_invitation(self):
        self.request()
        lead = self.db.query(SalesLead).one()
        url = f'/superadmin/sales-leads/{lead.id}/create-organization'
        self.assertEqual(self.client.post(url).status_code, 409)
        self.assertEqual(self.client.patch(f'/superadmin/sales-leads/{lead.id}', json=dict(status='approved', notes='Reviewed')).status_code, 200)
        response = self.client.post(url)
        self.assertEqual(response.status_code, 201, response.text)
        token = response.json()['invitation_token']
        self.assertNotEqual(self.db.query(Invitation).one().token, token)
        self.assertEqual(self.client.post(url).status_code, 409)
        result = self.client.post('/organization/invitations/accept', json=dict(token=token, password='SecureExample123!', name='School Admin'))
        self.assertEqual(result.status_code, 200, result.text)
        self.assertNotIn('access_token', result.json())
        self.assertEqual(self.client.post('/organization/invitations/accept', json=dict(token=token, password='SecureExample123!', name='School Admin')).status_code, 400)

    def test_existing_account_password_expiration_and_legacy_invitation(self):
        user = self.db.get(User, 1)
        user.hashed_password = hash_password('CorrectPassword123')
        self.db.add(Invitation(email=user.email, organization_id=1, role='teacher', token='legacy-valid-token-123456',
            expires_at=datetime.utcnow()+timedelta(days=1), accepted=False))
        self.db.commit()
        payload = dict(token='legacy-valid-token-123456', name='Existing', password='WrongPassword123')
        self.assertEqual(self.client.post('/organization/invitations/accept', json=payload).status_code, 401)
        self.assertFalse(self.db.query(Invitation).one().accepted)
        payload['password'] = 'CorrectPassword123'
        self.assertEqual(self.client.post('/organization/invitations/accept', json=payload).status_code, 200)
        row, token = invitations.new_invitation('expired@example.com', 2, 'admin')
        row.expires_at = datetime.utcnow()-timedelta(seconds=1)
        self.db.add(row); self.db.commit()
        payload['token'] = token
        self.assertEqual(self.client.post('/organization/invitations/accept', json=payload).status_code, 400)

    def test_non_superadmin_cannot_read_or_create(self):
        self.db.get(User, 1).is_superadmin = False
        self.db.commit()
        self.assertEqual(self.client.get('/superadmin/sales-leads').status_code, 403)
        self.assertEqual(self.client.post('/superadmin/sales-leads/1/create-organization').status_code, 403)

    def test_provisioning_failure_rolls_back_school_and_request_link(self):
        self.request()
        lead = self.db.query(SalesLead).one()
        lead.status = 'approved'
        self.db.commit()
        lead_id = lead.id
        with patch('app.crud.classroom.seed_grades', side_effect=RuntimeError('Synthetic failure')):
            with self.assertRaises(RuntimeError):
                self.client.post(f'/superadmin/sales-leads/{lead_id}/create-organization')
        self.assertEqual(self.db.query(Organization).count(), 2)
        self.assertIsNone(self.db.get(SalesLead, lead_id).tenant_id)
        self.assertEqual(self.db.get(SalesLead, lead_id).status, 'approved')

    def test_request_validation_and_rate_limit(self):
        self.assertEqual(self.client.post('/school-requests', json={}).status_code, 422)
        self.app.dependency_overrides.pop(require_request_access)
        with patch('app.services.school_registration.redis_client.eval', return_value=[6, 60]):
            self.assertEqual(self.request().status_code, 429)

    def test_existing_login_and_cross_tenant_invitation_rejection(self):
        from app.models.users import OrganizationMember
        user = self.db.get(User, 1)
        user.hashed_password = hash_password('CorrectPassword123')
        self.db.add(OrganizationMember(user_id=1, organization_id=1, role='admin'))
        user.email = 'existing@example.com'
        row, token = invitations.new_invitation(user.email, 2, 'admin')
        self.db.add(row); self.db.commit()
        payload = dict(token=token, name='Existing', password='CorrectPassword123')
        self.assertEqual(self.client.post('/organization/invitations/accept', json=payload).status_code, 409)
        self.assertFalse(self.db.get(Invitation, row.id).accepted)
        with patch.dict('os.environ', {'SECRET_KEY': 'test-only-onboarding-key-0123456789-abcdef'}):
            response = self.client.post('/auth/login', json=dict(email=user.email, password='CorrectPassword123'))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn('access_token', response.json())

if __name__ == '__main__':
    unittest.main()
