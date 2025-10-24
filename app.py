import os
import io
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, send_from_directory, send_file
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime, timezone
import uuid
import xlsxwriter

# =============================================================
# TIMEZONE CONFIGURATION - INDONESIA TIME
# =============================================================
import pytz
INDONESIA_TZ = pytz.timezone('Asia/Jakarta')

def get_indonesia_time():
    """Get current time in Indonesia timezone"""
    return datetime.now(INDONESIA_TZ)

# =============================================================
# CONFIGURATION IMPORT
# =============================================================
from config import Config

# =============================================================
# MODEL IMPORTS
# =============================================================
from models import db, User, Report, Comment, Feedback, Category, Location

# =============================================================
# FLASK APP INITIALIZATION
# =============================================================
app = Flask(__name__)
app.config.from_object(Config)

# =============================================================
# EXTENSIONS INITIALIZATION
# =============================================================
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# =============================================================
# FILE UPLOAD CONFIGURATION
# =============================================================
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'mp4', 'mov', 'avi'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def generate_ticket_number():
    return f"CR-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

# =============================================================
# ROUTES
# =============================================================
@app.route('/')
def index():
    # Get some stats for the homepage
    total_reports = Report.query.count()
    resolved_reports = Report.query.filter_by(status='resolved').count()
    return render_template('index.html', 
                          total_reports=total_reports, 
                          resolved_reports=resolved_reports)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            if user.role == 'admin':
                return redirect(next_page or url_for('admin_dashboard'))
            else:
                return redirect(next_page or url_for('dashboard_student'))
        else:
            flash('Username atau password salah', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        # HANYA BISA DAFTAR SEBAGAI STUDENT UNTUK REGISTRASI PUBLIK
        role = 'student'
        
        if password != confirm_password:
            flash('Password tidak cocok', 'error')
            return render_template('register.html')
        
        if User.query.filter_by(username=username).first():
            flash('Username sudah digunakan', 'error')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email sudah digunakan', 'error')
            return render_template('register.html')
        
        user = User(username=username, email=email, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        flash('Registrasi berhasil! Silakan login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/admin/users/new', methods=['GET', 'POST'])
@login_required
def create_admin_user():
    """Route khusus untuk admin membuat admin/user baru"""
    if current_user.role != 'admin':
        flash('Anda tidak memiliki akses ke halaman ini', 'error')
        return redirect(url_for('dashboard_student'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        role = request.form.get('role', 'student')
        
        # Validasi
        if password != confirm_password:
            flash('Password tidak cocok', 'error')
            return render_template('admin_create_user.html')
        
        if User.query.filter_by(username=username).first():
            flash('Username sudah digunakan', 'error')
            return render_template('admin_create_user.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email sudah digunakan', 'error')
            return render_template('admin_create_user.html')
        
        # Buat user baru
        user = User(username=username, email=email, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        flash(f'Akun {role} berhasil dibuat!', 'success')
        return redirect(url_for('admin_dashboard'))
    
    return render_template('admin_create_user.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard/student')
@login_required
def dashboard_student():
    if current_user.role != 'student':
        return redirect(url_for('admin_dashboard'))
    
    user_reports = Report.query.filter_by(user_id=current_user.id).order_by(Report.created_at.desc()).all()
    return render_template('dashboard_student.html', reports=user_reports)

@app.route('/reports/history')
@login_required
def report_history():
    if current_user.role != 'student':
        return redirect(url_for('admin_dashboard'))
    
    user_reports = Report.query.filter_by(user_id=current_user.id).order_by(Report.created_at.desc()).all()
    categories = Category.query.all()
    
    return render_template('report_history.html', reports=user_reports, categories=categories)

@app.route('/dashboard/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        return redirect(url_for('dashboard_student'))
    
    # Get stats for admin dashboard
    total_reports = Report.query.count()
    submitted_reports = Report.query.filter_by(status='submitted').count()
    in_progress_reports = Report.query.filter_by(status='in_progress').count()
    resolved_reports = Report.query.filter_by(status='resolved').count()
    
    # Get recent reports for the table
    reports = Report.query.order_by(Report.created_at.desc()).limit(10).all()
    
    # Get reports by category
    categories = Category.query.all()
    category_data = []
    for category in categories:
        count = Report.query.filter_by(category=category.name).count()
        category_data.append({'name': category.name, 'count': count})
    
    # Get reports by location
    locations = Location.query.all()
    location_data = []
    for location in locations:
        count = Report.query.filter_by(location=location.name).count()
        location_data.append({'name': location.name, 'count': count})
    
    return render_template('admin_dashboard.html', 
                          total_reports=total_reports,
                          submitted_reports=submitted_reports,
                          in_progress_reports=in_progress_reports,
                          resolved_reports=resolved_reports,
                          category_data=category_data,
                          location_data=location_data,
                          reports=reports)

@app.route('/report/new', methods=['GET', 'POST'])
@login_required
def new_report():
    if current_user.role != 'student':
        return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        category = request.form.get('category')
        location = request.form.get('location')
        priority = request.form.get('priority')
        anonymous = True if request.form.get('anonymous') else False
        
        # Handle file upload
        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '' and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                # Add timestamp to avoid filename conflicts
                filename = f"{get_indonesia_time().strftime('%Y%m%d%H%M%S')}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image_filename = filename
        
        ticket_number = generate_ticket_number()
        
        report = Report(
            title=title,
            description=description,
            category=category,
            location=location,
            priority=priority,
            anonymous=anonymous,
            image_filename=image_filename,
            ticket_number=ticket_number,
            user_id=current_user.id
        )
        
        db.session.add(report)
        db.session.commit()
        
        # Add points to user
        current_user.points += 10
        db.session.commit()
        
        print(f"✅ LAPORAN DIBUAT:")
        print(f"   - Ticket: {ticket_number}")
        print(f"   - User: {current_user.username} (ID: {current_user.id})")
        print(f"   - Anonymous: {anonymous}")
        print(f"   - Created At: {report.created_at}")
        print(f"   - WIB Time: {report.get_formatted_created_at()}")
        
        flash('Laporan berhasil dikirim!', 'success')
        return redirect(url_for('dashboard_student'))
    
    categories = Category.query.all()
    locations = Location.query.all()
    return render_template('report_form.html', categories=categories, locations=locations)

@app.route('/report/<int:report_id>')
@login_required
def report_detail(report_id):
    report = Report.query.get_or_404(report_id)
    
    # Check if user has permission to view this report
    if current_user.role == 'student' and report.user_id != current_user.id:
        flash('Anda tidak memiliki akses ke laporan ini', 'error')
        return redirect(url_for('dashboard_student'))
    
    comments = Comment.query.filter_by(report_id=report_id).order_by(Comment.created_at).all()
    return render_template('report_detail.html', report=report, comments=comments)

@app.route('/report/<int:report_id>/comment', methods=['POST'])
@login_required
def add_comment(report_id):
    report = Report.query.get_or_404(report_id)
    
    # Check if user has permission to comment on this report
    if current_user.role == 'student' and report.user_id != current_user.id:
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    content = request.form.get('content')
    
    # Handle file upload for comment
    image_filename = None
    if 'image' in request.files:
        file = request.files['image']
        if file and file.filename != '' and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_filename = filename
    
    comment = Comment(
        content=content,
        is_admin=(current_user.role == 'admin'),
        image_filename=image_filename,
        report_id=report_id,
        user_id=current_user.id
    )
    
    db.session.add(comment)
    
    # Update report status if admin is commenting for the first time
    if current_user.role == 'admin' and report.status == 'submitted':
        report.status = 'in_progress'
        report.updated_at = datetime.utcnow()
    
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/report/<int:report_id>/status', methods=['POST'])
@login_required
def update_report_status(report_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    report = Report.query.get_or_404(report_id)
    status = request.form.get('status')
    
    if status in ['submitted', 'in_progress', 'resolved']:
        report.status = status
        report.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'success': True})
    
    return jsonify({'success': False, 'message': 'Status tidak valid'})

@app.route('/report/<int:report_id>/feedback', methods=['POST'])
@login_required
def add_feedback(report_id):
    report = Report.query.get_or_404(report_id)
    
    # Check if user has permission to add feedback to this report
    if current_user.role != 'student' or report.user_id != current_user.id:
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    # Check if report is resolved
    if report.status != 'resolved':
        return jsonify({'success': False, 'message': 'Laporan belum selesai'})
    
    rating = request.form.get('rating')
    comment = request.form.get('comment')
    
    feedback = Feedback(
        rating=int(rating),
        comment=comment,
        report_id=report_id
    )
    
    # Check if feedback already exists
    if report.feedback:
        db.session.delete(report.feedback)
    
    db.session.add(feedback)
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/reports/<int:report_id>/feedback')
@login_required
def get_feedback(report_id):
    """API untuk mendapatkan data feedback"""
    report = Report.query.get_or_404(report_id)
    
    # Check if user has permission to view this feedback
    if current_user.role == 'student' and report.user_id != current_user.id:
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    if not report.feedback:
        return jsonify({'success': False, 'message': 'Feedback tidak ditemukan'})
    
    feedback_data = {
        'rating': report.feedback.rating,
        'comment': report.feedback.comment,
        'created_at': report.feedback.get_formatted_created_at()
    }
    
    return jsonify({'success': True, 'feedback': feedback_data})

@app.route('/admin/reports')
@login_required
def admin_reports():
    if current_user.role != 'admin':
        return redirect(url_for('dashboard_student'))
    
    # Get filter parameters
    category_filter = request.args.get('category', '')
    location_filter = request.args.get('location', '')
    status_filter = request.args.get('status', '')
    priority_filter = request.args.get('priority', '')
    
    # Build query
    query = Report.query
    
    if category_filter:
        query = query.filter_by(category=category_filter)
    if location_filter:
        query = query.filter_by(location=location_filter)
    if status_filter:
        query = query.filter_by(status=status_filter)
    if priority_filter:
        query = query.filter_by(priority=priority_filter)
    
    reports = query.order_by(Report.created_at.desc()).all()
    categories = Category.query.all()
    locations = Location.query.all()
    
    return render_template('admin_reports.html', 
                          reports=reports, 
                          categories=categories, 
                          locations=locations,
                          current_filters={
                              'category': category_filter,
                              'location': location_filter,
                              'status': status_filter,
                              'priority': priority_filter
                          })

@app.route('/admin/reports/<int:report_id>/delete', methods=['POST'])
@login_required
def delete_report(report_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    report = Report.query.get_or_404(report_id)
    
    # Hanya boleh menghapus laporan yang sudah selesai
    if report.status != 'resolved':
        return jsonify({
            'success': False, 
            'message': 'Hanya boleh menghapus laporan yang sudah selesai'
        })
    
    try:
        # Hapus semua komentar terkait laporan
        Comment.query.filter_by(report_id=report_id).delete()
        
        # Hapus feedback jika ada
        if report.feedback:
            db.session.delete(report.feedback)
        
        # Hapus file gambar jika ada
        if report.image_filename:
            try:
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], report.image_filename)
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception as e:
                print(f"Error deleting file: {e}")
        
        # Hapus laporan
        db.session.delete(report)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Laporan berhasil dihapus'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Terjadi kesalahan saat menghapus laporan'})

@app.route('/admin/reports/export')
@login_required
def export_reports():
    if current_user.role != 'admin':
        return redirect(url_for('dashboard_student'))
    
    # Get filter parameters from request
    category_filter = request.args.get('category', '')
    location_filter = request.args.get('location', '')
    status_filter = request.args.get('status', '')
    priority_filter = request.args.get('priority', '')
    
    # Build query (sama seperti di admin_reports)
    query = Report.query
    
    if category_filter:
        query = query.filter_by(category=category_filter)
    if location_filter:
        query = query.filter_by(location=location_filter)
    if status_filter:
        query = query.filter_by(status=status_filter)
    if priority_filter:
        query = query.filter_by(priority=priority_filter)
    
    reports = query.order_by(Report.created_at.desc()).all()
    
    # Create Excel file in memory
    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output)
    worksheet = workbook.add_worksheet('Laporan')
    
    # Add header styles
    header_format = workbook.add_format({
        'bold': True,
        'bg_color': '#3498db',
        'color': 'white',
        'border': 1
    })
    
    # Add data format
    data_format = workbook.add_format({'border': 1})
    
    # Write headers
    headers = [
        'No. Tiket', 'Judul', 'Pelapor', 'Kategori', 'Lokasi', 
        'Status', 'Prioritas', 'Deskripsi', 'Tanggal Dibuat', 
        'Tanggal Diupdate', 'Jumlah Komentar'
    ]
    
    for col, header in enumerate(headers):
        worksheet.write(0, col, header, header_format)
        worksheet.set_column(col, col, 15)  # Set column width
    
    # Set specific column widths
    worksheet.set_column(1, 1, 30)  # Judul column wider
    worksheet.set_column(7, 7, 40)  # Deskripsi column wider
    
    # Write data
    for row, report in enumerate(reports, 1):
        worksheet.write(row, 0, report.ticket_number, data_format)
        worksheet.write(row, 1, report.title, data_format)
        worksheet.write(row, 2, report.author.username if not report.anonymous else 'Anonim', data_format)
        worksheet.write(row, 3, report.category, data_format)
        worksheet.write(row, 4, report.location, data_format)
        worksheet.write(row, 5, report.status, data_format)
        worksheet.write(row, 6, report.priority, data_format)
        worksheet.write(row, 7, report.description, data_format)
        worksheet.write(row, 8, report.created_at.strftime('%Y-%m-%d %H:%M'), data_format)
        worksheet.write(row, 9, report.updated_at.strftime('%Y-%m-%d %H:%M'), data_format)
        worksheet.write(row, 10, len(report.comments), data_format)
    
    workbook.close()
    output.seek(0)
    
    # Create filename with timestamp and filters
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f'laporan_kampus_{timestamp}'
    
    if category_filter:
        filename += f'_{category_filter}'
    if status_filter:
        filename += f'_{status_filter}'
    
    filename += '.xlsx'
    
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

@app.route('/admin/categories', methods=['GET', 'POST'])
@login_required
def manage_categories():
    if current_user.role != 'admin':
        return redirect(url_for('dashboard_student'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        
        category = Category(name=name, description=description)
        db.session.add(category)
        db.session.commit()
        
        flash('Kategori berhasil ditambahkan', 'success')
        return redirect(url_for('manage_categories'))
    
    categories = Category.query.all()
    
    # Hitung jumlah laporan untuk setiap kategori
    categories_with_counts = []
    for category in categories:
        reports_count = Report.query.filter_by(category=category.name).count()
        categories_with_counts.append({
            'category': category,
            'reports_count': reports_count
        })
    
    return render_template('admin_categories.html', categories_with_counts=categories_with_counts)

@app.route('/admin/categories/<int:category_id>/delete', methods=['POST'])
@login_required
def delete_category(category_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    category = Category.query.get_or_404(category_id)
    
    # Check if category is being used in any reports
    reports_count = Report.query.filter_by(category=category.name).count()
    if reports_count > 0:
        return jsonify({
            'success': False, 
            'message': f'Tidak dapat menghapus kategori karena digunakan dalam {reports_count} laporan'
        })
    
    try:
        db.session.delete(category)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Kategori berhasil dihapus'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Terjadi kesalahan saat menghapus kategori'})

@app.route('/admin/locations', methods=['GET', 'POST'])
@login_required
def manage_locations():
    if current_user.role != 'admin':
        return redirect(url_for('dashboard_student'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        
        location = Location(name=name, description=description)
        db.session.add(location)
        db.session.commit()
        
        flash('Lokasi berhasil ditambahkan', 'success')
        return redirect(url_for('manage_locations'))
    
    locations = Location.query.all()
    
    # Hitung jumlah laporan untuk setiap lokasi
    locations_with_counts = []
    for location in locations:
        reports_count = Report.query.filter_by(location=location.name).count()
        locations_with_counts.append({
            'location': location,
            'reports_count': reports_count
        })
    
    return render_template('admin_locations.html', locations_with_counts=locations_with_counts)

@app.route('/admin/locations/<int:location_id>/delete', methods=['POST'])
@login_required
def delete_location(location_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    location = Location.query.get_or_404(location_id)
    
    # Check if location is being used in any reports
    reports_count = Report.query.filter_by(location=location.name).count()
    if reports_count > 0:
        return jsonify({
            'success': False, 
            'message': f'Tidak dapat menghapus lokasi karena digunakan dalam {reports_count} laporan'
        })
    
    try:
        db.session.delete(location)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Lokasi berhasil dihapus'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Terjadi kesalahan saat menghapus lokasi'})

@app.route('/admin/locations/<int:location_id>/edit', methods=['POST'])
@login_required
def edit_location(location_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    location = Location.query.get_or_404(location_id)
    
    name = request.form.get('name')
    description = request.form.get('description')
    
    if not name:
        return jsonify({'success': False, 'message': 'Nama lokasi tidak boleh kosong'})
    
    try:
        # Cek jika nama sudah digunakan oleh lokasi lain
        existing_location = Location.query.filter(Location.name == name, Location.id != location_id).first()
        if existing_location:
            return jsonify({'success': False, 'message': 'Nama lokasi sudah digunakan'})
        
        location.name = name
        location.description = description
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Lokasi berhasil diperbarui'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Terjadi kesalahan saat memperbarui lokasi'})

@app.route('/admin/categories/<int:category_id>/edit', methods=['POST'])
@login_required
def edit_category(category_id):
    if current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'})
    
    category = Category.query.get_or_404(category_id)
    
    name = request.form.get('name')
    description = request.form.get('description')
    
    if not name:
        return jsonify({'success': False, 'message': 'Nama kategori tidak boleh kosong'})
    
    try:
        # Cek jika nama sudah digunakan oleh kategori lain
        existing_category = Category.query.filter(Category.name == name, Category.id != category_id).first()
        if existing_category:
            return jsonify({'success': False, 'message': 'Nama kategori sudah digunakan'})
        
        category.name = name
        category.description = description
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Kategori berhasil diperbarui'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Terjadi kesalahan saat memperbarui kategori'})

@app.route('/leaderboard')
def leaderboard():
    # Get top 10 users with most points
    top_users = User.query.filter_by(role='student').order_by(User.points.desc()).limit(10).all()
    return render_template('leaderboard.html', top_users=top_users)

@app.route('/faq')
def faq():
    return render_template('faq.html')

# API endpoints for statistics
@app.route('/api/stats')
@login_required
def api_stats():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'})
    
    # Monthly trend data (last 6 months)
    monthly_data = []
    for i in range(5, -1, -1):
        month = datetime.now().month - i
        year = datetime.now().year
        if month <= 0:
            month += 12
            year -= 1
        
        count = Report.query.filter(
            db.extract('year', Report.created_at) == year,
            db.extract('month', Report.created_at) == month
        ).count()
        
        monthly_data.append({
            'month': f"{year}-{month:02d}",
            'count': count
        })
    
    return jsonify({
        'monthly_trend': monthly_data
    })

# Initialize database with sample data
def init_db():
    with app.app_context():
        # Create all tables
        db.create_all()
        
        # Create default categories if they don't exist
        if Category.query.count() == 0:
            categories = [
                Category(name='Kebersihan', description='Masalah kebersihan lingkungan kampus'),
                Category(name='Fasilitas Rusak', description='Fasilitas kampus yang rusak atau tidak berfungsi'),
                Category(name='Keamanan', description='Masalah keamanan di lingkungan kampus'),
                Category(name='Parkir', description='Masalah parkir kendaraan'),
                Category(name='Lainnya', description='Laporan lainnya')
            ]
            for category in categories:
                db.session.add(category)
        
        # Create default locations if they don't exist
        if Location.query.count() == 0:
            locations = [
                Location(name='Gedung A', description='Gedung Administrasi'),
                Location(name='Gedung B', description='Gedung Kuliah'),
                Location(name='Perpustakaan', description='Gedung Perpustakaan'),
                Location(name='Kantin', description='Area Kantin'),
                Location(name='Parkir Utara', description='Area Parkir Utara'),
                Location(name='Parkir Selatan', description='Area Parkir Selatan')
            ]
            for location in locations:
                db.session.add(location)
        
        # Create admin user if doesn't exist
        if User.query.filter_by(role='admin').count() == 0:
            admin = User(username='admin', email='admin@kampus.ac.id', role='admin')
            admin.set_password('admin123')
            db.session.add(admin)
        
        # Create demo student user
        if User.query.filter_by(username='demo_student').count() == 0:
            student = User(username='demo_student', email='student@kampus.ac.id', role='student')
            student.set_password('demo123')
            db.session.add(student)
        
        db.session.commit()
        print("Database initialized successfully!")

if __name__ == '__main__':
    # Initialize database
    init_db()
    
    # Run the application
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=app.config['DEBUG']
    )