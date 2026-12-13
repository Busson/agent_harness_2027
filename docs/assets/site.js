// Seletor de língua: guarda a escolha, para a raiz do site abrir nela da próxima vez.
// O link já aponta para a mesma página na outra língua; leva junto a seção aberta.
document.addEventListener("click", (evento) => {
  const link = evento.target.closest(".linguas a[data-lingua]");
  if (!link) return;
  try { localStorage.setItem("lingua", link.dataset.lingua); } catch {}
  if (location.hash) {
    evento.preventDefault();
    location.href = link.getAttribute("href") + location.hash;
  }
});

// Botão "Copiar" dos blocos de código. Os textos vêm do próprio botão, na língua da página.
document.addEventListener("click", async (evento) => {
  const botao = evento.target.closest(".copiar");
  if (!botao) return;
  const original = botao.textContent;
  const codigo = botao.closest("figure").querySelector("code").innerText;
  try {
    await navigator.clipboard.writeText(codigo);
    botao.textContent = botao.dataset.copiado || "Copied";
  } catch {
    botao.textContent = botao.dataset.erro || "Copy failed";
  }
  setTimeout(() => (botao.textContent = original), 1800);
});

// Índice "Nesta página": marca a seção que está sendo lida.
const linksIndice = [...document.querySelectorAll(".indice a")];
if (linksIndice.length) {
  const titulos = linksIndice.map((a) => document.getElementById(a.hash.slice(1)));
  const marcar = () => {
    // A seção atual é a do último título que já passou de 30% da altura da tela.
    let atual = 0;
    titulos.forEach((t, i) => { if (t && t.getBoundingClientRect().top < window.innerHeight * 0.3) atual = i; });
    linksIndice.forEach((a, i) => a.classList.toggle("ativo", i === atual));
  };
  window.addEventListener("scroll", marcar, { passive: true });
  marcar();
}
