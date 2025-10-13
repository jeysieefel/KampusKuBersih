// Theme Toggle
document.addEventListener('DOMContentLoaded', function() {
    // Theme toggle functionality
    const themeToggle = document.getElementById('theme-toggle');
    const currentTheme = localStorage.getItem('theme') || 'light';
    
    if (currentTheme === 'dark') {
        document.documentElement.setAttribute('data-theme', 'dark');
        if (themeToggle) themeToggle.innerHTML = '<i class="fas fa-sun"></i>';
    }
    
    if (themeToggle) {
        themeToggle.addEventListener('click', function() {
            const currentTheme = document.documentElement.getAttribute('data-theme');
            if (currentTheme === 'dark') {
                document.documentElement.removeAttribute('data-theme');
                themeToggle.innerHTML = '<i class="fas fa-moon"></i>';
                localStorage.setItem('theme', 'light');
            } else {
                document.documentElement.setAttribute('data-theme', 'dark');
                themeToggle.innerHTML = '<i class="fas fa-sun"></i>';
                localStorage.setItem('theme', 'dark');
            }
        });
    }
    
    // Initialize tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    const tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // File upload preview
    const fileInputs = document.querySelectorAll('input[type="file"]');
    fileInputs.forEach(input => {
        input.addEventListener('change', function(e) {
            const fileName = e.target.files[0]?.name;
            if (fileName) {
                const label = this.nextElementSibling;
                if (label && label.classList.contains('custom-file-label')) {
                    label.textContent = fileName;
                }
            }
        });
    });
    
    // Rating stars
    const ratingContainers = document.querySelectorAll('.rating');
    ratingContainers.forEach(container => {
        const stars = container.querySelectorAll('.star');
        let currentRating = 0;
        
        stars.forEach((star, index) => {
            star.addEventListener('click', function() {
                currentRating = index + 1;
                updateStars();
                
                // If there's a hidden input for the rating, update it
                const ratingInput = container.parentElement.querySelector('input[name="rating"]');
                if (ratingInput) {
                    ratingInput.value = currentRating;
                }
            });
            
            star.addEventListener('mouseover', function() {
                highlightStars(index);
            });
        });
        
        container.addEventListener('mouseleave', function() {
            updateStars();
        });
        
        function highlightStars(index) {
            stars.forEach((star, i) => {
                if (i <= index) {
                    star.classList.add('active');
                } else {
                    star.classList.remove('active');
                }
            });
        }
        
        function updateStars() {
            stars.forEach((star, i) => {
                if (i < currentRating) {
                    star.classList.add('active');
                } else {
                    star.classList.remove('active');
                }
            });
        }
    });
    
    // Progress bar animation
    const progressBars = document.querySelectorAll('.progress-bar');
    progressBars.forEach(bar => {
        const width = bar.style.width;
        bar.style.width = '0';
        setTimeout(() => {
            bar.style.width = width;
        }, 300);
    });
    
    // Auto-hide alerts
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.style.opacity = '0';
            setTimeout(() => {
                alert.remove();
            }, 300);
        }, 5000);
    });
    
    // Form validation
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const requiredFields = form.querySelectorAll('[required]');
            let valid = true;
            
            requiredFields.forEach(field => {
                if (!field.value.trim()) {
                    valid = false;
                    field.classList.add('is-invalid');
                } else {
                    field.classList.remove('is-invalid');
                }
            });
            
            if (!valid) {
                e.preventDefault();
                alert('Harap isi semua field yang wajib diisi.');
            }
        });
    });
    
    // Real-time notifications simulation
    if (typeof io !== 'undefined') {
        const socket = io();
        
        socket.on('new_report', function(data) {
            showNotification('Laporan Baru', `Laporan baru dari ${data.user}`, 'info');
        });
        
        socket.on('report_updated', function(data) {
            showNotification('Status Diperbarui', `Laporan #${data.ticket} telah diperbarui`, 'success');
        });
        
        socket.on('new_comment', function(data) {
            showNotification('Komentar Baru', `Ada komentar baru pada laporan Anda`, 'info');
        });
    }
    
    function showNotification(title, message, type) {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `alert alert-${type} notification`;
        notification.innerHTML = `
            <strong>${title}</strong>
            <p>${message}</p>
            <button type="button" class="close" data-dismiss="alert">&times;</button>
        `;
        
        // Add to notification container or create one
        let container = document.getElementById('notification-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'notification-container';
            container.style.position = 'fixed';
            container.style.top = '20px';
            container.style.right = '20px';
            container.style.zIndex = '9999';
            container.style.maxWidth = '300px';
            document.body.appendChild(container);
        }
        
        container.appendChild(notification);
        
        // Auto remove after 5 seconds
        setTimeout(() => {
            notification.style.opacity = '0';
            setTimeout(() => {
                notification.remove();
            }, 300);
        }, 5000);
        
        // Close button functionality
        const closeBtn = notification.querySelector('.close');
        closeBtn.addEventListener('click', function() {
            notification.style.opacity = '0';
            setTimeout(() => {
                notification.remove();
            }, 300);
        });
    }
    
    // Chart initialization for admin dashboard
    if (document.getElementById('categoryChart') || document.getElementById('monthlyTrendChart')) {
        loadCharts();
    }
});

// Function to load charts
function loadCharts() {
    // Fetch chart data from API
    fetch('/api/stats')
        .then(response => response.json())
        .then(data => {
            // Category chart
            if (data.category_data && document.getElementById('categoryChart')) {
                const ctx = document.getElementById('categoryChart').getContext('2d');
                new Chart(ctx, {
                    type: 'pie',
                    data: {
                        labels: data.category_data.map(item => item.name),
                        datasets: [{
                            data: data.category_data.map(item => item.count),
                            backgroundColor: [
                                '#3498db', '#2ecc71', '#e74c3c', '#f39c12', '#9b59b6',
                                '#1abc9c', '#d35400', '#34495e', '#7f8c8d', '#27ae60'
                            ]
                        }]
                    },
                    options: {
                        responsive: true,
                        plugins: {
                            legend: {
                                position: 'bottom'
                            }
                        }
                    }
                });
            }
            
            // Monthly trend chart
            if (data.monthly_trend && document.getElementById('monthlyTrendChart')) {
                const ctx = document.getElementById('monthlyTrendChart').getContext('2d');
                new Chart(ctx, {
                    type: 'line',
                    data: {
                        labels: data.monthly_trend.map(item => item.month),
                        datasets: [{
                            label: 'Jumlah Laporan',
                            data: data.monthly_trend.map(item => item.count),
                            borderColor: '#3498db',
                            backgroundColor: 'rgba(52, 152, 219, 0.1)',
                            fill: true,
                            tension: 0.4
                        }]
                    },
                    options: {
                        responsive: true,
                        scales: {
                            y: {
                                beginAtZero: true
                            }
                        }
                    }
                });
            }
        })
        .catch(error => {
            console.error('Error loading chart data:', error);
        });
}

// Function to update report status
function updateReportStatus(reportId, status) {
    fetch(`/report/${reportId}/status`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: `status=${status}`
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            location.reload();
        } else {
            alert('Gagal memperbarui status: ' + data.message);
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Terjadi kesalahan saat memperbarui status');
    });
}

// Function to submit feedback
function submitFeedback(reportId) {
    const rating = document.querySelector('input[name="rating"]:checked')?.value;
    const comment = document.querySelector('textarea[name="comment"]')?.value;
    
    if (!rating) {
        alert('Harap berikan rating');
        return;
    }
    
    fetch(`/report/${reportId}/feedback`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: `rating=${rating}&comment=${comment || ''}`
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('Terima kasih atas feedback Anda!');
            location.reload();
        } else {
            alert('Gagal mengirim feedback: ' + data.message);
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Terjadi kesalahan saat mengirim feedback');
    });
}

// Function to add comment
function addComment(reportId) {
    const content = document.getElementById('comment-content').value;
    const imageInput = document.getElementById('comment-image');
    
    if (!content.trim()) {
        alert('Komentar tidak boleh kosong');
        return;
    }
    
    const formData = new FormData();
    formData.append('content', content);
    if (imageInput.files[0]) {
        formData.append('image', imageInput.files[0]);
    }
    
    fetch(`/report/${reportId}/comment`, {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            location.reload();
        } else {
            alert('Gagal menambahkan komentar: ' + data.message);
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Terjadi kesalahan saat menambahkan komentar');
    });
}

// Search and filter functionality
function applyFilters() {
    const category = document.getElementById('category-filter').value;
    const location = document.getElementById('location-filter').value;
    const status = document.getElementById('status-filter').value;
    const priority = document.getElementById('priority-filter').value;
    
    let url = window.location.pathname + '?';
    const params = [];
    
    if (category) params.push(`category=${category}`);
    if (location) params.push(`location=${location}`);
    if (status) params.push(`status=${status}`);
    if (priority) params.push(`priority=${priority}`);
    
    window.location.href = url + params.join('&');
}

function clearFilters() {
    window.location.href = window.location.pathname;
}