
/* =====================================
   STUDENT ID MANAGEMENT SYSTEM
   JavaScript Functionality
===================================== */


/* 1. Confirm Before Deleting Student */

function confirmDelete() {
    return confirm("Are you sure you want to delete this student record?");
}


/* 2. Preview Student Photograph */

function previewStudentPhoto(event) {

    const file = event.target.files[0];

    if (!file) {
        return;
    }

    const allowedTypes = ["image/jpeg", "image/png"];

    if (!allowedTypes.includes(file.type)) {
        alert("Please select a JPG or PNG image.");
        event.target.value = "";
        return;
    }

    const preview = document.getElementById("photo-preview");

    if (preview) {
        preview.src = URL.createObjectURL(file);
        preview.style.display = "block";
    }
}


/* 3. Validate Student Registration Form */

function validateStudentForm() {

    const enrollment = document.getElementById("enrollment_number");

    if (enrollment && enrollment.value.trim() === "") {
        alert("Please enter the enrollment number.");
        enrollment.focus();
        return false;
    }

    return true;
}


/* 4. Print Student ID Card */

function printStudentID() {
    window.print();
}
