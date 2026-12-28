// Preparing questions takes a few seconds, so say so and stop a second click.
for (const form of document.querySelectorAll('[data-busy]')) {
  form.addEventListener('submit', () => {
    const button = form.querySelector('button')
    button.textContent = form.dataset.busy
    button.disabled = true
  })
}
