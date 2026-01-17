// Form Validation
document.addEventListener('DOMContentLoaded', function() {
    // Add custom validation for email domain
    const emailInputs = document.querySelectorAll('input[type="email"]');
    emailInputs.forEach(input => {
        input.addEventListener('input', function() {
            const email = this.value;
            if (email && !email.endsWith('@lspu.edu.ph')) { // Replace with your institution's domain
                this.setCustomValidity('Please use your institutional email address');
            } else {
                this.setCustomValidity('');
            }
        });
    });

    // Prevent form resubmission on page refresh
    if (window.history.replaceState) {
        window.history.replaceState(null, null, window.location.href);
    }

    // Initialize tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'))
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl)
    });

    // File upload preview
    const fileInput = document.querySelector('input[type="file"]');
    if (fileInput) {
        fileInput.addEventListener('change', function(e) {
            const fileName = e.target.files[0].name;
            const fileLabel = document.querySelector('.custom-file-label');
            if (fileLabel) {
                fileLabel.textContent = fileName;
            }
        });
    }
});

// Timer for OTP expiration
function startOTPTimer(duration) {
    let timer = duration;
    const timerDisplay = document.getElementById('otpTimer');
    
    if (timerDisplay) {
        const interval = setInterval(function() {
            const minutes = parseInt(timer / 60, 10);
            const seconds = parseInt(timer % 60, 10);

            timerDisplay.textContent = minutes + ':' + (seconds < 10 ? '0' : '') + seconds;

            if (--timer < 0) {
                clearInterval(interval);
                timerDisplay.textContent = 'OTP Expired';
                const otpInput = document.querySelector('input[name="otp"]');
                if (otpInput) {
                    otpInput.disabled = true;
                }
            }
        }, 1000);
    }
}

// Voting form validation
function validateVotingForm() {
    const form = document.getElementById('votingForm');
    if (form) {
        form.addEventListener('submit', function(e) {
            const positions = form.querySelectorAll('.position-section');
            let isValid = true;

            positions.forEach(position => {
                const radios = position.querySelectorAll('input[type="radio"]');
                const checked = Array.from(radios).some(radio => radio.checked);
                
                if (!checked) {
                    isValid = false;
                    const positionName = position.querySelector('h3').textContent;
                    alert(`Please select a candidate for ${positionName}`);
                }
            });

            if (!isValid) {
                e.preventDefault();
            }
        });
    }
}

// Admin dashboard charts
function initializeCharts() {
    const chartElements = document.querySelectorAll('[id^="chart"]');
    chartElements.forEach(element => {
        const ctx = element.getContext('2d');
        if (ctx) {
            // Chart configuration will be handled by the specific pages
        }
    });
}

// Export results to CSV
function exportResults() {
    const table = document.querySelector('table');
    if (!table) return;

    let csv = [];
    const rows = table.querySelectorAll('tr');
    
    rows.forEach(row => {
        const cols = row.querySelectorAll('td,th');
        const rowData = Array.from(cols).map(col => col.textContent);
        csv.push(rowData.join(','));
    });

    const csvContent = 'data:text/csv;charset=utf-8,' + csv.join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', 'voting_results.csv');
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

// Student list import
function handleFileImport(event) {
    const file = event.target.files[0];
    if (file) {
        const reader = new FileReader();
        reader.onload = function(e) {
            const text = e.target.result;
            const rows = text.split('\n');
            // Process CSV data
            // Implementation will depend on backend requirements
        };
        reader.readAsText(file);
    }
}

// Error handling
function showError(message) {
    const errorDiv = document.createElement('div');
    errorDiv.className = 'alert alert-danger alert-dismissible fade show';
    errorDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    document.querySelector('.container').prepend(errorDiv);
}