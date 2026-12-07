"""
SuperAdmin Routes
Comprehensive API endpoints for superadmin dashboard management
"""

from flask import Blueprint, request, jsonify, session
from datetime import datetime
from werkzeug.security import generate_password_hash
from sqlalchemy import func
from models import db, Admin, Student, Candidate, Vote, VotingStatus, ActivityLog

superadmin_bp = Blueprint('superadmin', __name__, url_prefix='/api/superadmin')


# ==================== UTILITY FUNCTIONS ====================

def log_activity(action, details=""):
    """Log admin activity for audit trail."""
    try:
        log = ActivityLog(
            action=f"{action} - {details}" if details else action,
            timestamp=datetime.utcnow()
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"Error logging activity: {e}")


def check_superadmin():
    """Verify the current session belongs to the superadmin account."""
    admin_id = session.get('admin_id')
    if not admin_id:
        return False
    admin = Admin.query.get(admin_id)
    return bool(admin and admin.username == 'superadmin')


def sync_vote_counts():
    """Recalculate votes_count for all candidates from the Vote table."""
    counts = dict(
        db.session.query(Vote.candidate_id, func.count(Vote.id))
        .group_by(Vote.candidate_id)
        .all()
    )
    for candidate in Candidate.query.all():
        candidate.votes_count = counts.get(candidate.id, 0)


# ==================== DASHBOARD STATS ====================

@superadmin_bp.route('/stats', methods=['GET'])
def get_stats():
    """Get overall system statistics."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        return jsonify({
            'total_admins': Admin.query.count(),
            'total_students': Student.query.count(),
            'total_votes': Vote.query.count(),
            'total_candidates': Candidate.query.count()
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# ==================== ADMIN MANAGEMENT ====================

@superadmin_bp.route('/admins', methods=['GET'])
def get_admins():
    """Get all admin users."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        admins = Admin.query.order_by(Admin.id.asc()).all()
        admins_list = [{
            'id': admin.id,
            'username': admin.username,
            'created_at': admin.created_at.isoformat() if admin.created_at else None
        } for admin in admins]

        return jsonify({'admins': admins_list}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/admins/create', methods=['POST'])
def create_admin():
    """Create a new admin account."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        data = request.get_json(silent=True) or {}
        username = (data.get('username') or '').strip()
        password = (data.get('password') or '').strip()

        if not username or not password:
            return jsonify({'success': False, 'message': 'Username and password required'}), 400
        if len(username) < 3:
            return jsonify({'success': False, 'message': 'Username must be at least 3 characters'}), 400
        if len(password) < 6:
            return jsonify({'success': False, 'message': 'Password must be at least 6 characters'}), 400

        if Admin.query.filter_by(username=username).first():
            return jsonify({'success': False, 'message': 'Admin already exists'}), 400

        new_admin = Admin(
            username=username,
            password=generate_password_hash(password),
            created_at=datetime.utcnow()
        )
        db.session.add(new_admin)
        db.session.commit()

        log_activity('CREATE_ADMIN', f"Created admin: {username}")
        return jsonify({'success': True, 'message': 'Admin created successfully'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/admins/<int:admin_id>', methods=['DELETE'])
def delete_admin(admin_id):
    """Delete an admin account (protecting superadmin)."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        admin = Admin.query.get(admin_id)
        if not admin:
            return jsonify({'success': False, 'message': 'Admin not found'}), 404

        if admin.username == 'superadmin' or admin.id == session.get('admin_id'):
            return jsonify({'success': False, 'message': 'Cannot delete the active superadmin account'}), 400

        username = admin.username
        db.session.delete(admin)
        db.session.commit()

        log_activity('DELETE_ADMIN', f"Deleted admin: {username}")
        return jsonify({'success': True, 'message': 'Admin deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


# ==================== STUDENT MANAGEMENT ====================

@superadmin_bp.route('/students', methods=['GET'])
def get_students():
    """Get all students."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        students = Student.query.order_by(Student.id.asc()).all()
        students_list = [{
            'id': student.id,
            'student_id': student.student_id,
            'full_name': student.full_name,
            'email': student.email,
            'program': student.program,
            'is_verified': student.is_verified,
            'has_voted': bool(student.has_voted or student.votes)
        } for student in students]

        return jsonify({'students': students_list}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/students/search', methods=['GET'])
def search_students():
    """Search students by ID, name, or email."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        query = request.args.get('q', '').strip()
        if not query:
            return get_students()

        students = Student.query.filter(
            (Student.student_id.ilike(f'%{query}%')) |
            (Student.full_name.ilike(f'%{query}%')) |
            (Student.email.ilike(f'%{query}%'))
        ).all()

        students_list = [{
            'id': student.id,
            'student_id': student.student_id,
            'full_name': student.full_name,
            'email': student.email,
            'program': student.program,
            'is_verified': student.is_verified,
            'has_voted': bool(student.has_voted or student.votes)
        } for student in students]

        return jsonify({'students': students_list}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/students/<int:student_id>/reset-vote', methods=['POST'])
def reset_student_vote(student_id):
    """Reset a student's voting status and remove their votes."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        student = Student.query.get(student_id)
        if not student:
            return jsonify({'success': False, 'message': 'Student not found'}), 404

        Vote.query.filter_by(student_id=student_id).delete()
        student.has_voted = False
        sync_vote_counts()
        db.session.commit()

        log_activity('RESET_STUDENT_VOTE', f"Reset vote for: {student.full_name} ({student.student_id})")
        return jsonify({'success': True, 'message': 'Student voting status reset'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/students/<int:student_id>', methods=['DELETE'])
def delete_student(student_id):
    """Delete a student and recalculate candidate vote counts."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        student = Student.query.get(student_id)
        if not student:
            return jsonify({'success': False, 'message': 'Student not found'}), 404

        student_name = student.full_name
        db.session.delete(student)
        db.session.flush()
        sync_vote_counts()
        db.session.commit()

        log_activity('DELETE_STUDENT', f"Deleted student: {student_name}")
        return jsonify({'success': True, 'message': 'Student deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


# ==================== CANDIDATE MANAGEMENT ====================

@superadmin_bp.route('/candidates', methods=['GET'])
def get_candidates():
    """Get all candidates."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        candidates = Candidate.query.order_by(Candidate.position.asc(), Candidate.name.asc()).all()
        candidates_list = [{
            'id': candidate.id,
            'name': candidate.name,
            'position': candidate.position,
            'votes_count': candidate.votes_count if candidate.votes_count is not None else len(candidate.votes)
        } for candidate in candidates]

        return jsonify({'candidates': candidates_list}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/candidates/create', methods=['POST'])
def create_candidate():
    """Create a new candidate."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        data = request.get_json(silent=True) or {}
        name = (data.get('name') or '').strip()
        position = (data.get('position') or '').strip()

        if not name or not position:
            return jsonify({'success': False, 'message': 'Name and position required'}), 400

        new_candidate = Candidate(name=name, position=position, votes_count=0)
        db.session.add(new_candidate)
        db.session.commit()

        log_activity('CREATE_CANDIDATE', f"Created candidate: {name} for {position}")
        return jsonify({'success': True, 'message': 'Candidate created successfully'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/candidates/<int:candidate_id>', methods=['DELETE'])
def delete_candidate(candidate_id):
    """Delete a candidate and their associated votes."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        candidate = Candidate.query.get(candidate_id)
        if not candidate:
            return jsonify({'success': False, 'message': 'Candidate not found'}), 404

        name = candidate.name
        db.session.delete(candidate)
        db.session.commit()

        log_activity('DELETE_CANDIDATE', f"Deleted candidate: {name}")
        return jsonify({'success': True, 'message': 'Candidate deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


# ==================== SYSTEM SETTINGS ====================

@superadmin_bp.route('/voting-status', methods=['GET'])
def get_voting_status():
    """Get current voting status from the VotingStatus table."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        voting_status = VotingStatus.query.first()
        is_active = bool(voting_status and voting_status.is_active)
        return jsonify({
            'is_active': is_active,
            'start_time': voting_status.start_time.isoformat() if voting_status and voting_status.start_time else None,
            'end_time': voting_status.end_time.isoformat() if voting_status and voting_status.end_time else None
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/voting-status', methods=['POST'])
def set_voting_status():
    """Set voting status (active/inactive) in the VotingStatus table."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        data = request.get_json(silent=True) or {}
        status = bool(data.get('status', False))

        voting_status = VotingStatus.query.first()
        if not voting_status:
            voting_status = VotingStatus()
            db.session.add(voting_status)

        voting_status.is_active = status
        if status:
            voting_status.start_time = datetime.now()
            voting_status.end_time = None
        else:
            voting_status.end_time = datetime.now()

        db.session.commit()

        status_text = 'ACTIVE' if status else 'INACTIVE'
        log_activity('VOTING_STATUS_CHANGE', f"Changed voting status to: {status_text}")

        return jsonify({'success': True, 'message': f'Voting status set to {status_text}'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/reset-votes', methods=['POST'])
def reset_all_votes():
    """Reset all votes, candidate counts, and student voting flags."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        vote_count = Vote.query.count()
        Vote.query.delete()
        Student.query.update({Student.has_voted: False})
        Candidate.query.update({Candidate.votes_count: 0})
        db.session.commit()

        log_activity('RESET_ALL_VOTES', f"Deleted {vote_count} votes and reset all statuses")
        return jsonify({'success': True, 'message': f'All {vote_count} votes have been reset'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/reset-student-status', methods=['POST'])
def reset_student_status():
    """Reset voting status for all students and clear votes."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        vote_count = Vote.query.count()
        Vote.query.delete()
        Student.query.update({Student.has_voted: False})
        Candidate.query.update({Candidate.votes_count: 0})
        db.session.commit()

        log_activity('RESET_STUDENT_STATUS', f"Reset voting status, deleted {vote_count} votes")
        return jsonify({'success': True, 'message': 'All student voting status has been reset'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/cleanup-database', methods=['POST'])
def cleanup_database():
    """Clean up database - remove orphaned records and resync vote counts."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        orphaned_votes = Vote.query.filter(
            (~Vote.student_id.in_(db.session.query(Student.id))) |
            (~Vote.candidate_id.in_(db.session.query(Candidate.id))) |
            (Vote.student_id.is_(None)) |
            (Vote.candidate_id.is_(None))
        ).delete(synchronize_session=False)

        sync_vote_counts()
        db.session.commit()

        log_activity('DATABASE_CLEANUP', f"Cleaned {orphaned_votes} orphaned records")
        return jsonify({'success': True, 'message': f'Database cleaned: {orphaned_votes} orphaned records removed'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


# ==================== ACTIVITY LOGS ====================

@superadmin_bp.route('/logs', methods=['GET'])
def get_logs():
    """Get activity logs."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        logs = ActivityLog.query.order_by(ActivityLog.timestamp.desc()).limit(100).all()
        logs_list = [{
            'id': log.id,
            'action': log.action,
            'timestamp': log.timestamp.isoformat() if log.timestamp else None
        } for log in logs]

        return jsonify({'logs': logs_list}), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@superadmin_bp.route('/clear-logs', methods=['POST'])
def clear_logs():
    """Clear all activity logs."""
    if not check_superadmin():
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    try:
        log_count = ActivityLog.query.count()
        ActivityLog.query.delete()
        db.session.commit()

        return jsonify({'success': True, 'message': f'Cleared {log_count} activity logs'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
