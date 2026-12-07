import os
import tempfile
import unittest

# Point SQLAlchemy at a temporary database before importing app
_tmp_db = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
_tmp_db.close()
os.environ['DATABASE_URL'] = f'sqlite:///{_tmp_db.name}'

from app import app, db, initialize_database
from models import Admin, Student, Candidate, Vote, VotingStatus, ActivityLog, PasswordReset


class VotingSystemTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        with app.app_context():
            initialize_database()

    @classmethod
    def tearDownClass(cls):
        with app.app_context():
            db.session.remove()
            db.engine.dispose()
        if os.path.exists(_tmp_db.name):
            os.remove(_tmp_db.name)

    def setUp(self):
        self.client = app.test_client()

    def test_01_public_pages(self):
        for path in ['/', '/index', '/history', '/candidates', '/results', '/voting_status', '/get_candidates']:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"Failed on {path}")

    def test_02_superadmin_requires_auth(self):
        resp = self.client.get('/api/superadmin/stats')
        self.assertEqual(resp.status_code, 401)
        resp = self.client.get('/superadmin')
        self.assertEqual(resp.status_code, 302)

    def test_03_student_registration_otp_and_login_flow(self):
        # Register student
        reg = self.client.post('/register_student', json={
            'first_name': 'Jane',
            'middle_name': 'M',
            'last_name': 'Doe',
            'email': 'jane.doe@ccs.edu',
            'student_id': '2026-0001',
            'program': 'BSCS',
            'year_level': '3rd Year',
            'section': 'A',
            'major': 'None',
            'generated_otp': '123456',
            'username': 'janedoe',
            'password': 'TempPassword1!',
        })
        self.assertEqual(reg.status_code, 201)

        # Unverified student cannot log in
        login_unverified = self.client.post('/login', data={
            'login_username': 'janedoe',
            'login_password': 'TempPassword1!',
        })
        self.assertEqual(login_unverified.status_code, 200)
        with self.client.session_transaction() as sess:
            self.assertNotIn('student_id', sess)

        # Wrong OTP fails
        bad_otp = self.client.post('/verify_otp', data={
            'email': 'jane.doe@ccs.edu',
            'otp': '000000',
        })
        self.assertEqual(bad_otp.status_code, 401)

        # Correct OTP succeeds
        good_otp = self.client.post('/verify_otp', data={
            'email': 'jane.doe@ccs.edu',
            'otp': '123456',
        })
        self.assertEqual(good_otp.status_code, 200)
        self.assertTrue(good_otp.get_json()['success'])

        # First login redirects to /change_password
        login_ok = self.client.post('/login', data={
            'login_username': 'janedoe',
            'login_password': 'TempPassword1!',
        }, follow_redirects=False)
        self.assertEqual(login_ok.status_code, 302)
        self.assertIn('/change_password', login_ok.headers['Location'])

        # Student cannot bypass change_password to access student_dashboard
        dash_redirect = self.client.get('/student_dashboard', follow_redirects=False)
        self.assertEqual(dash_redirect.status_code, 302)
        self.assertIn('/change_password', dash_redirect.headers['Location'])

        # Change password
        cp = self.client.post('/change_password', data={
            'new_password': 'NewStrongPassword123',
            'confirm_password': 'NewStrongPassword123',
        }, follow_redirects=False)
        self.assertEqual(cp.status_code, 302)
        self.assertIn('/student_dashboard', cp.headers['Location'])

    def test_04_forgot_password_protection(self):
        # Cannot reset password without verified code
        bypass = self.client.post('/forgot_password', data={
            'step3_email': 'jane.doe@ccs.edu',
            'new_password': 'HackedPassword123',
            'confirm_password': 'HackedPassword123',
        })
        self.assertIn(b'invalid or expired', bypass.data)

        # Send + verify + reset works
        send = self.client.post('/send_reset_code', data={
            'email': 'jane.doe@ccs.edu',
            'reset_code': '654321',
        })
        self.assertEqual(send.status_code, 200)

        verify = self.client.post('/verify_reset_code', data={
            'email': 'jane.doe@ccs.edu',
            'reset_code': '654321',
        })
        self.assertEqual(verify.status_code, 200)

        reset = self.client.post('/forgot_password', data={
            'step3_email': 'jane.doe@ccs.edu',
            'new_password': 'ResetPassword123',
            'confirm_password': 'ResetPassword123',
        }, follow_redirects=False)
        self.assertEqual(reset.status_code, 302)

    def test_05_admin_and_voting_flow(self):
        # Login as admin
        self.client.get('/logout')
        admin_login = self.client.post('/login', data={
            'login_username': 'admin',
            'login_password': 'admin123',
        }, follow_redirects=False)
        self.assertEqual(admin_login.status_code, 302)
        self.assertIn('/admin/dashboard', admin_login.headers['Location'])

        # Admin adds a student via /admin/students/add
        add_stu = self.client.post('/admin/students/add', data={
            'student_id': '2026-0002',
            'full_name': 'John Mark Smith',
            'email': 'john.smith@ccs.edu',
        }, follow_redirects=False)
        self.assertEqual(add_stu.status_code, 302)

        # Admin adds candidates (1 President, 2 IT Representatives)
        self.client.post('/admin/manage_candidates', data={'name': 'Alice Pres', 'position': 'President'})
        self.client.post('/admin/manage_candidates', data={'name': 'Bob IT 1', 'position': 'IT Representative'})
        self.client.post('/admin/manage_candidates', data={'name': 'Carol IT 2', 'position': 'IT Representative'})
        self.client.post('/admin/manage_candidates', data={'name': 'Temp Cand', 'position': 'Auditor'})

        with app.app_context():
            pres = Candidate.query.filter_by(name='Alice Pres').first()
            it1 = Candidate.query.filter_by(name='Bob IT 1').first()
            it2 = Candidate.query.filter_by(name='Carol IT 2').first()
            temp_c = Candidate.query.filter_by(name='Temp Cand').first()
            pres_id, it1_id, it2_id, temp_id = pres.id, it1.id, it2.id, temp_c.id

        # Admin deletes Temp Cand
        del_c = self.client.post(f'/admin/delete_candidate/{temp_id}')
        self.assertEqual(del_c.status_code, 200)
        self.assertTrue(del_c.get_json()['success'])

        # Login as student while voting is INACTIVE -> shows closed state, no ballot
        self.client.get('/logout')
        self.client.post('/login', data={
            'login_username': 'janedoe',
            'login_password': 'ResetPassword123',
        })
        closed_dash = self.client.get('/student_dashboard')
        self.assertIn(b'Voting is Currently Closed', closed_dash.data)
        inactive_vote = self.client.post('/submit_vote', data={'President': str(pres_id)})
        self.assertEqual(inactive_vote.status_code, 400)

        # Before voting, /receipt redirects back to /student_dashboard
        early_receipt = self.client.get('/receipt', follow_redirects=False)
        self.assertEqual(early_receipt.status_code, 302)
        self.assertIn('/student_dashboard', early_receipt.headers['Location'])

        # Admin starts voting
        self.client.get('/logout')
        self.client.post('/login', data={'login_username': 'admin', 'login_password': 'admin123'})
        start = self.client.post('/start_voting')
        self.assertTrue(start.get_json()['success'])

        # Student logs in and votes (single-select + multi-select of 2!)
        self.client.get('/logout')
        self.client.post('/login', data={'login_username': 'janedoe', 'login_password': 'ResetPassword123'})
        vote_resp = self.client.post('/submit_vote', data={
            'President': str(pres_id),
            'IT Representative': [str(it1_id), str(it2_id)],
        })
        self.assertEqual(vote_resp.status_code, 200)
        vote_json = vote_resp.get_json()
        self.assertTrue(vote_json['success'])
        self.assertEqual(vote_json['redirect_url'], '/receipt')

        # Server-verified /receipt shows recorded candidate names & receipt ID
        receipt_page = self.client.get('/receipt')
        self.assertEqual(receipt_page.status_code, 200)
        self.assertIn(b'Alice Pres', receipt_page.data)
        self.assertIn(b'Bob IT 1', receipt_page.data)
        self.assertIn(b'Carol IT 2', receipt_page.data)

        # Revisiting /student_dashboard shows Ballot Locked (cannot vote twice)
        locked_dash = self.client.get('/student_dashboard')
        self.assertEqual(locked_dash.status_code, 200)
        self.assertIn(b'Ballot Locked', locked_dash.data)
        self.assertNotIn(b'id="submitBallot"', locked_dash.data)

        # Verify all 3 votes recorded and counts incremented
        with app.app_context():
            self.assertEqual(Candidate.query.get(pres_id).votes_count, 1)
            self.assertEqual(Candidate.query.get(it1_id).votes_count, 1)
            self.assertEqual(Candidate.query.get(it2_id).votes_count, 1)

        # Double voting rejected
        double_vote = self.client.post('/submit_vote', data={'President': str(pres_id)})
        self.assertEqual(double_vote.status_code, 400)
        self.assertIn('already voted', double_vote.get_json()['message'].lower())

    def test_06_superadmin_operations_and_sync(self):
        self.client.get('/logout')
        sa_login = self.client.post('/login', data={
            'login_username': 'superadmin',
            'login_password': 'superadmin123',
        }, follow_redirects=False)
        self.assertEqual(sa_login.status_code, 302)
        self.assertIn('/superadmin', sa_login.headers['Location'])

        # Voting status matches DB (currently active)
        vs = self.client.get('/api/superadmin/voting-status')
        self.assertEqual(vs.status_code, 200)
        self.assertTrue(vs.get_json()['is_active'])

        # Toggle voting status via superadmin
        vs_off = self.client.post('/api/superadmin/voting-status', json={'status': False})
        self.assertEqual(vs_off.status_code, 200)
        with app.app_context():
            self.assertFalse(VotingStatus.query.first().is_active)

        # Reset all votes and verify Student.has_voted and Candidate.votes_count reset to 0/False
        reset = self.client.post('/api/superadmin/reset-votes')
        self.assertEqual(reset.status_code, 200)
        with app.app_context():
            self.assertEqual(Vote.query.count(), 0)
            self.assertEqual(Student.query.filter_by(has_voted=True).count(), 0)
            self.assertEqual(Candidate.query.filter(Candidate.votes_count > 0).count(), 0)

        # Activity logs recorded
        logs = self.client.get('/api/superadmin/logs')
        self.assertEqual(logs.status_code, 200)
        self.assertGreater(len(logs.get_json()['logs']), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
