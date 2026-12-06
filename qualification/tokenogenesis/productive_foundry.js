const form = document.querySelector("#construction");
const number = new Intl.NumberFormat(document.documentElement.lang === "fr" ? "fr-CA" : "en-CA");
const display = (numerator, denominator = 1n) => {
    const whole = numerator / denominator;
    const remainder = numerator % denominator;
    if (remainder === 0n) return `${number.format(whole)} USD`;
    return `${number.format(numerator)}/${number.format(denominator)} USD`;
};

function calculate(event) {
    event.preventDefault();
    const data = new FormData(form);
    const get = (name) => BigInt(form.elements.namedItem(name).valueAsNumber);
    const count = get("buyers");
    const core = get("core");
    const available = get("capital");
    const charge = get("route");
    const net = get("success") * count * (225000n - charge) - 100n * core;
    const staged = data.has("staged");
    let disbursed = core;
    let required = core;
    for (let index = 0n; index < count; index += 1n) {
        disbursed += 75000n + charge;
        if (disbursed > required) required = disbursed;
        if (staged) disbursed -= 300000n;
    }
    document.querySelector("#expected").textContent = display(net, 100n);
    document.querySelector("#funding").textContent = display(required);
    const gap = required > available ? required - available : 0n;
    document.querySelector("#gap").textContent = display(gap);
    document.querySelector("#check").textContent = form.dataset[net > 0n && gap === 0n ? "fits" : "decline"];
}

form.addEventListener("submit", calculate);
