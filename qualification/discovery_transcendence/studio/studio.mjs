import { forecast } from "./reserve.mjs";

const language = document.documentElement.lang;
const labels = language === "fr" ? {
  summary: (funded, total) => `${funded} ${funded === 1 ? "période financée" : "périodes financées"} sur ${total}.`,
  covered: "Couverte", insufficient: "Fonds insuffisants",
  FORMAT: "Saisissez deux montants entiers par ligne.",
  OVERFLOW: "La valeur dépasse la limite du moteur (9 223 372 036 854 775 807).",
  LENGTH: "Utilisez un maximum de 64 périodes.",
} : {
  summary: (funded, total) => `${funded} of ${total} ${total === 1 ? "period" : "periods"} funded.`,
  covered: "Covered", insufficient: "Insufficient funds",
  FORMAT: "Enter two whole amounts per line.",
  OVERFLOW: "The value exceeds the engine limit (9,223,372,036,854,775,807).",
  LENGTH: "Use at most 64 periods.",
};
const format = new Intl.NumberFormat(language === "fr" ? "fr-CA" : "en-CA");
const form = document.querySelector("#planner");
const opening = document.querySelector("#opening");
const schedule = document.querySelector("#schedule");
const summary = document.querySelector("#summary");
const periods = document.querySelector("#periods");
const details = document.querySelector("#details");

function render() {
  periods.replaceChildren();
  details.hidden = true;
  let result;
  try {
    result = forecast(opening.value, schedule.value);
  } catch (error) {
    if (!(error instanceof RangeError)) throw error;
    summary.textContent = labels[error.message];
    return;
  }
  summary.textContent = labels.summary(result.funded, result.total);
  result.rows.forEach(({ available, maximum, covered }, index) => {
    const row = periods.insertRow();
    for (const value of [index + 1, format.format(available), format.format(maximum),
                        covered ? labels.covered : labels.insufficient]) {
      row.insertCell().textContent = value;
    }
  });
  details.hidden = false;
}

function example() {
  opening.value = "900000000000000000";
  schedule.value = ["0 87000000000000000", "0 111000000000000000", "22000000000000000 139000000000000000",
                    "0 850000000000000000", "900000000000000000 87000000000000000"].join("\n");
  render();
}

form.addEventListener("submit", event => {
  event.preventDefault();
  render();
});
document.querySelector("#example").addEventListener("click", example);
example();
