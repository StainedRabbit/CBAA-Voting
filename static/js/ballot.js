document.querySelectorAll(".position-card").forEach((fieldset) => {
  const max = Number(fieldset.dataset.max || "1");
  const options = fieldset.querySelectorAll('input[type="checkbox"], input[type="radio"]');
  const checkboxes = fieldset.querySelectorAll('input[type="checkbox"]');
  const selectionCount = fieldset.querySelector(".selection-count");

  const updateCount = () => {
    const checked = fieldset.querySelectorAll('input[type="checkbox"]:checked, input[type="radio"]:checked');
    if (selectionCount) {
      selectionCount.textContent = `${checked.length} selected`;
    }
  };

  checkboxes.forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      const checked = fieldset.querySelectorAll('input[type="checkbox"]:checked');
      if (checked.length > max) {
        checkbox.checked = false;
        alert(`You can select up to ${max} candidate(s) for this position.`);
      }
      updateCount();
    });
  });

  options.forEach((option) => option.addEventListener("change", updateCount));
  updateCount();
});

const ballotForm = document.getElementById("ballot-form");

if (ballotForm) {
  ballotForm.addEventListener("submit", () => {
    ballotForm.querySelectorAll(".submit-ballot-button").forEach((button) => {
      button.disabled = true;
      button.textContent = "Submitting...";
    });
  });
}
