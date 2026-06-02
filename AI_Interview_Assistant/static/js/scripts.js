const themeToggle = document.getElementById('themeToggle');
const body = document.body;
const storedTheme = localStorage.getItem('ai_interview_theme');

if (storedTheme === 'dark') {
    body.classList.remove('theme-light');
    body.classList.add('theme-dark');
}

if (themeToggle) {
    themeToggle.addEventListener('click', () => {
        const isDark = body.classList.toggle('theme-dark');
        if (isDark) {
            body.classList.remove('theme-light');
            localStorage.setItem('ai_interview_theme', 'dark');
        } else {
            body.classList.add('theme-light');
            localStorage.setItem('ai_interview_theme', 'light');
        }
    });
}
