// Auto-submit form when file is selected
document.querySelectorAll('.file-input').forEach(input => {
    input.addEventListener('change', function() {
        if (this.files.length > 0) {
            this.closest('form').submit();
        }
    });
});

// Show full preview modal
function showFullPreview(filename) {
    const modal = document.getElementById('previewModal');
    const pdfPreview = document.getElementById('pdfPreview');
    const imagePreview = document.getElementById('imagePreview');
    
    // Check file type
    if (filename.endsWith('.pdf')) {
        pdfPreview.src = `/uploads/${filename}`;
        pdfPreview.style.display = 'block';
        imagePreview.style.display = 'none';
    } else {
        imagePreview.src = `/uploads/${filename}`;
        imagePreview.style.display = 'block';
        pdfPreview.style.display = 'none';
    }
    
    modal.style.display = 'block';
}

// Close modal
function closeModal() {
    document.getElementById('previewModal').style.display = 'none';
}

// Close modal when clicking outside the content
window.onclick = function(event) {
    const modal = document.getElementById('previewModal');
    if (event.target === modal) {
        closeModal();
    }
}

// Close modal with Escape key
document.onkeydown = function(evt) {
    evt = evt || window.event;
    if (evt.key === "Escape") {
        closeModal();
    }
};