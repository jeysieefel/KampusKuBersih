from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone
import pytz

db = SQLAlchemy()

# Timezone Indonesia
INDONESIA_TZ = pytz.timezone('Asia/Jakarta')

def get_indonesia_time():
    """Get current time in Indonesia timezone"""
    return datetime.now(INDONESIA_TZ)

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128))
    role = db.Column(db.String(20), nullable=False, default='student')  # Default sebagai student
    points = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=lambda: get_indonesia_time())
    
    reports = db.relationship('Report', backref='author', lazy=True, cascade='all, delete-orphan')
    comments = db.relationship('Comment', backref='user', lazy=True, cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_report_count(self):
        """Get total number of reports by this user"""
        return len(self.reports)
    
    def get_resolved_report_count(self):
        """Get number of resolved reports by this user"""
        return len([r for r in self.reports if r.status == 'resolved'])
    
    def get_active_report_count(self):
        """Get number of active (non-resolved) reports by this user"""
        return len([r for r in self.reports if r.status != 'resolved'])
    
    def get_user_stats(self):
        """Get comprehensive user statistics"""
        return {
            'total_reports': self.get_report_count(),
            'resolved_reports': self.get_resolved_report_count(),
            'active_reports': self.get_active_report_count(),
            'points': self.points,
            'member_since': self.created_at.strftime('%d %B %Y')
        }
    
    def get_formatted_created_at(self):
        """Get formatted registration date"""
        return self.created_at.strftime('%d %B %Y %H:%M WIB')
    
    def __repr__(self):
        return f'<User {self.username} ({self.role})>'

class Report(db.Model):
    __tablename__ = 'reports'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False, index=True)
    location = db.Column(db.String(100), nullable=False, index=True)
    priority = db.Column(db.String(20), nullable=False)  # 'low', 'medium', 'high'
    status = db.Column(db.String(20), default='submitted', index=True)  # 'submitted', 'in_progress', 'resolved'
    image_filename = db.Column(db.String(255))
    anonymous = db.Column(db.Boolean, default=False)
    ticket_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=lambda: get_indonesia_time(), index=True)
    updated_at = db.Column(db.DateTime, default=lambda: get_indonesia_time(), onupdate=lambda: get_indonesia_time())
    
    comments = db.relationship('Comment', backref='report', lazy=True, cascade='all, delete-orphan')
    feedback = db.relationship('Feedback', backref='report', uselist=False, lazy=True, cascade='all, delete-orphan')
    
    def get_author_name(self):
        """Get author name with anonymous handling"""
        if self.anonymous:
            return "Anonim"
        return self.author.username
    
    def get_author_info(self):
        """Get detailed author information"""
        if self.anonymous:
            return {
                'name': 'Anonim',
                'username': 'anonymous',
                'user_id': None,
                'role': 'anonymous'
            }
        return {
            'name': self.author.username,
            'username': self.author.username,
            'user_id': self.author.id,
            'role': self.author.role
        }
    
    def get_formatted_created_at(self):
        """Get formatted Indonesia time for created_at"""
        return self.created_at.strftime('%d %B %Y %H:%M WIB')
    
    def get_formatted_updated_at(self):
        """Get formatted Indonesia time for updated_at"""
        return self.updated_at.strftime('%d %B %Y %H:%M WIB')
    
    def get_days_since_creation(self):
        """Get number of days since report was created"""
        from datetime import datetime
        now = get_indonesia_time()
        delta = now - self.created_at
        return delta.days
    
    def get_comment_count(self):
        """Get total number of comments"""
        return len(self.comments)
    
    def get_admin_comment_count(self):
        """Get number of admin comments"""
        return len([c for c in self.comments if c.is_admin])
    
    def get_user_comment_count(self):
        """Get number of user comments"""
        return len([c for c in self.comments if not c.is_admin])
    
    def has_feedback(self):
        """Check if report has feedback"""
        return self.feedback is not None
    
    def get_feedback_info(self):
        """Get feedback information if exists"""
        if not self.feedback:
            return None
        return {
            'rating': self.feedback.rating,
            'comment': self.feedback.comment,
            'created_at': self.feedback.get_formatted_created_at()
        }
    
    def get_report_timeline(self):
        """Get report timeline information"""
        timeline = [
            {
                'event': 'Dibuat',
                'timestamp': self.get_formatted_created_at(),
                'description': f'Laporan dibuat oleh {self.get_author_name()}'
            }
        ]
        
        # Add status changes
        if self.status != 'submitted':
            timeline.append({
                'event': 'Diproses',
                'timestamp': self.get_formatted_updated_at(),
                'description': 'Laporan sedang diproses oleh admin'
            })
        
        if self.status == 'resolved':
            timeline.append({
                'event': 'Selesai',
                'timestamp': self.get_formatted_updated_at(),
                'description': 'Laporan telah diselesaikan'
            })
        
        # Add feedback if exists
        if self.has_feedback():
            timeline.append({
                'event': 'Feedback',
                'timestamp': self.feedback.get_formatted_created_at(),
                'description': f'Feedback diberikan ({self.feedback.rating}/5 bintang)'
            })
        
        return timeline
    
    def to_dict(self):
        """Convert report to dictionary for API responses"""
        return {
            'id': self.id,
            'ticket_number': self.ticket_number,
            'title': self.title,
            'description': self.description,
            'category': self.category,
            'location': self.location,
            'priority': self.priority,
            'status': self.status,
            'anonymous': self.anonymous,
            'author': self.get_author_info(),
            'image_filename': self.image_filename,
            'created_at': self.get_formatted_created_at(),
            'updated_at': self.get_formatted_updated_at(),
            'comment_count': self.get_comment_count(),
            'admin_comment_count': self.get_admin_comment_count(),
            'has_feedback': self.has_feedback(),
            'feedback': self.get_feedback_info(),
            'days_since_creation': self.get_days_since_creation()
        }
    
    def __repr__(self):
        return f'<Report {self.ticket_number} by {self.get_author_name()} - {self.status}>'

class Comment(db.Model):
    __tablename__ = 'comments'
    
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    image_filename = db.Column(db.String(255))
    report_id = db.Column(db.Integer, db.ForeignKey('reports.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=lambda: get_indonesia_time(), index=True)
    
    def get_author_name(self):
        """Get author name with role indication"""
        if self.is_admin:
            return "Admin"
        return self.user.username
    
    def get_author_role(self):
        """Get author role"""
        if self.is_admin:
            return "admin"
        return "user"
    
    def get_formatted_created_at(self):
        """Get formatted Indonesia time"""
        return self.created_at.strftime('%d %B %Y %H:%M WIB')
    
    def get_time_ago(self):
        """Get human-readable time ago"""
        from datetime import datetime
        now = get_indonesia_time()
        delta = now - self.created_at
        
        if delta.days > 0:
            return f"{delta.days} hari yang lalu"
        elif delta.seconds >= 3600:
            hours = delta.seconds // 3600
            return f"{hours} jam yang lalu"
        elif delta.seconds >= 60:
            minutes = delta.seconds // 60
            return f"{minutes} menit yang lalu"
        else:
            return "Baru saja"
    
    def to_dict(self):
        """Convert comment to dictionary for API responses"""
        return {
            'id': self.id,
            'content': self.content,
            'is_admin': self.is_admin,
            'author_name': self.get_author_name(),
            'author_role': self.get_author_role(),
            'image_filename': self.image_filename,
            'created_at': self.get_formatted_created_at(),
            'time_ago': self.get_time_ago(),
            'report_id': self.report_id,
            'user_id': self.user_id
        }
    
    def __repr__(self):
        return f'<Comment {self.id} by {self.get_author_name()} on Report {self.report_id}>'

class Feedback(db.Model):
    __tablename__ = 'feedbacks'
    
    id = db.Column(db.Integer, primary_key=True)
    rating = db.Column(db.Integer, nullable=False)  # 1-5
    comment = db.Column(db.Text)
    report_id = db.Column(db.Integer, db.ForeignKey('reports.id'), nullable=False, unique=True, index=True)
    created_at = db.Column(db.DateTime, default=lambda: get_indonesia_time())
    
    def get_rating_description(self):
        """Get human-readable rating description"""
        rating_descriptions = {
            1: "Sangat Buruk",
            2: "Buruk", 
            3: "Cukup",
            4: "Baik",
            5: "Sangat Baik"
        }
        return rating_descriptions.get(self.rating, "Tidak diketahui")
    
    def get_star_rating(self):
        """Get star rating representation"""
        full_stars = '★' * self.rating
        empty_stars = '☆' * (5 - self.rating)
        return full_stars + empty_stars
    
    def get_formatted_created_at(self):
        """Get formatted Indonesia time"""
        return self.created_at.strftime('%d %B %Y %H:%M WIB')
    
    def get_time_ago(self):
        """Get human-readable time ago"""
        from datetime import datetime
        now = get_indonesia_time()
        delta = now - self.created_at
        
        if delta.days > 0:
            return f"{delta.days} hari yang lalu"
        elif delta.seconds >= 3600:
            hours = delta.seconds // 3600
            return f"{hours} jam yang lalu"
        elif delta.seconds >= 60:
            minutes = delta.seconds // 60
            return f"{minutes} menit yang lalu"
        else:
            return "Baru saja"
    
    def to_dict(self):
        """Convert feedback to dictionary for API responses"""
        return {
            'id': self.id,
            'rating': self.rating,
            'rating_description': self.get_rating_description(),
            'star_rating': self.get_star_rating(),
            'comment': self.comment,
            'report_id': self.report_id,
            'created_at': self.get_formatted_created_at(),
            'time_ago': self.get_time_ago()
        }
    
    def __repr__(self):
        return f'<Feedback {self.id} for Report {self.report_id} - {self.rating}/5>'

class Category(db.Model):
    __tablename__ = 'categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False, index=True)
    description = db.Column(db.Text)
    
    def get_report_count(self):
        """Get number of reports in this category"""
        from sqlalchemy import func
        return Report.query.filter_by(category=self.name).count()
    
    def get_recent_reports(self, limit=5):
        """Get recent reports in this category"""
        return Report.query.filter_by(category=self.name).order_by(Report.created_at.desc()).limit(limit).all()
    
    def to_dict(self):
        """Convert category to dictionary for API responses"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'report_count': self.get_report_count()
        }
    
    def __repr__(self):
        return f'<Category {self.name}>'

class Location(db.Model):
    __tablename__ = 'locations'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    description = db.Column(db.Text)
    
    def get_report_count(self):
        """Get number of reports in this location"""
        from sqlalchemy import func
        return Report.query.filter_by(location=self.name).count()
    
    def get_recent_reports(self, limit=5):
        """Get recent reports in this location"""
        return Report.query.filter_by(location=self.name).order_by(Report.created_at.desc()).limit(limit).all()
    
    def get_reports_by_status(self):
        """Get report count by status for this location"""
        from sqlalchemy import func
        status_counts = {}
        for status in ['submitted', 'in_progress', 'resolved']:
            count = Report.query.filter_by(location=self.name, status=status).count()
            status_counts[status] = count
        return status_counts
    
    def to_dict(self):
        """Convert location to dictionary for API responses"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'report_count': self.get_report_count(),
            'status_counts': self.get_reports_by_status()
        }
    
    def __repr__(self):
        return f'<Location {self.name}>'

# Utility functions for database operations
def get_system_stats():
    """Get comprehensive system statistics"""
    from sqlalchemy import func
    
    total_reports = Report.query.count()
    total_users = User.query.count()
    total_comments = Comment.query.count()
    total_feedbacks = Feedback.query.count()
    
    # Reports by status
    submitted_reports = Report.query.filter_by(status='submitted').count()
    in_progress_reports = Report.query.filter_by(status='in_progress').count()
    resolved_reports = Report.query.filter_by(status='resolved').count()
    
    # Reports by priority
    high_priority = Report.query.filter_by(priority='high').count()
    medium_priority = Report.query.filter_by(priority='medium').count()
    low_priority = Report.query.filter_by(priority='low').count()
    
    # Users by role
    admin_users = User.query.filter_by(role='admin').count()
    student_users = User.query.filter_by(role='student').count()
    
    # Average rating
    avg_rating = db.session.query(func.avg(Feedback.rating)).scalar() or 0
    
    return {
        'total_reports': total_reports,
        'total_users': total_users,
        'total_comments': total_comments,
        'total_feedbacks': total_feedbacks,
        'reports_by_status': {
            'submitted': submitted_reports,
            'in_progress': in_progress_reports,
            'resolved': resolved_reports
        },
        'reports_by_priority': {
            'high': high_priority,
            'medium': medium_priority,
            'low': low_priority
        },
        'users_by_role': {
            'admin': admin_users,
            'student': student_users
        },
        'average_rating': round(avg_rating, 2),
        'resolution_rate': round((resolved_reports / total_reports * 100) if total_reports > 0 else 0, 2)
    }

def get_top_reporters(limit=10):
    """Get top users by number of reports"""
    return User.query.filter_by(role='student').order_by(
        db.func.array_length(User.reports, 1).desc()
    ).limit(limit).all()

def get_recent_activity(limit=20):
    """Get recent system activity"""
    recent_reports = Report.query.order_by(Report.created_at.desc()).limit(limit).all()
    recent_comments = Comment.query.order_by(Comment.created_at.desc()).limit(limit).all()
    
    activity = []
    
    for report in recent_reports:
        activity.append({
            'type': 'report',
            'action': 'created',
            'title': report.title,
            'user': report.get_author_name(),
            'timestamp': report.get_formatted_created_at(),
            'object': report
        })
    
    for comment in recent_comments:
        activity.append({
            'type': 'comment',
            'action': 'added',
            'title': f'Komentar pada #{comment.report.ticket_number}',
            'user': comment.get_author_name(),
            'timestamp': comment.get_formatted_created_at(),
            'object': comment
        })
    
    # Sort by timestamp and return limited results
    activity.sort(key=lambda x: x['timestamp'], reverse=True)
    return activity[:limit]