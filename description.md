# Web app Mentor mentee communication

We want to develop a web app with Flask Cors in Python to facilitate mentor-mentee communication. Here are the features we want:

- The interface should be SAP-like.
- The mentor and mentee will have separate login credentials. Passwords will be saved with hashes in a database. Here are the login specifications:
    - Mentor: Employee ID, password
    - Mentee: Student ID, password
- The mentee can access their:
    - Academic details (GPA, attendance in 3 subjects: Advanced Programming Laboratory, Compiler Deisgn, and ARM processors)
    - Leave requests
    - Mentor communication with a custom email-like body
    - View all previous leave requests in the body, all academic details of previous semesters, and previous mentor communication (both messages from mentee, status, and mentor feedback)
- The mentor has:
    - A dashboard showing five columns: All mentee names, mentee phone number, GPA, and aggregate attendance, any pending messages
    - Click to expand -> Show all mentee details, including any pending messages, message history, etc.
- We should be able to launch mentor and mentee from two port numbers and faciliate real-time communication using the messaging system. Make the messaging system email-like.