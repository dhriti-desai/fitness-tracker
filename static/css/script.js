// Dark mode toggle
const toggleBtn = document.getElementById('toggle-dark');
toggleBtn.addEventListener('click', () => {
    document.body.classList.toggle('dark-mode');
});

document.addEventListener("DOMContentLoaded", () => {
    const workoutList = document.querySelectorAll("li");
    workoutList.forEach((item, index) => {
        item.style.opacity = 0;
        setTimeout(() => {
            item.style.transition = "opacity 0.5s ease, transform 0.5s ease";
            item.style.opacity = 1;
            item.style.transform = "translateY(0)";
        }, index * 100); // stagger animation
    });
});

// Small animation for page load
document.addEventListener("DOMContentLoaded", () => {
  console.log("Fitness app loaded ✅");
});
