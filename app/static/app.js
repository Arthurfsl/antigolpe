// Comportamentos simples da página. Sem script inline, por causa da política de segurança (CSP).
"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const colar = document.getElementById("colar");
  const campo = document.getElementById("conteudo");
  const dica = document.getElementById("dica-colar");

  if (colar && campo) {
    colar.addEventListener("click", async () => {
      try {
        const texto = await navigator.clipboard.readText();
        if (!texto) throw new Error("vazio");
        campo.value = texto;
      } catch {
        // Alguns navegadores bloqueiam a leitura: mostra como colar à mão.
        if (dica) dica.hidden = false;
      }
      campo.focus();
    });
  }

  const placa = document.querySelector("[data-nivel]");
  if (!placa) return;
  const nivel = placa.dataset.nivel;

  const ouvir = document.getElementById("ouvir");
  if (ouvir) {
    if (!("speechSynthesis" in window)) {
      ouvir.hidden = true;
    } else {
      ouvir.addEventListener("click", () => {
        const partes = [
          nivel,
          placa.querySelector(".placa-frase")?.textContent,
          ...[...document.querySelectorAll(".sinal h3")].map((h) => h.textContent),
          "O que fazer agora.",
          ...[...document.querySelectorAll(".passos li")].map((li) => li.textContent),
        ];
        const fala = new SpeechSynthesisUtterance(partes.filter(Boolean).join(". "));
        fala.lang = "pt-BR";
        fala.rate = 0.9;
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(fala);
      });
    }
  }

  const ajuda = document.getElementById("pedir-ajuda");
  if (ajuda) {
    ajuda.addEventListener("click", () => {
      // Só o resultado vai na mensagem, nunca o texto original (privacidade).
      const resumo = "Verifiquei uma mensagem no site Anti-Golpe e o resultado foi: " + nivel +
        ". Pode me ajudar a conferir?";
      window.open("https://wa.me/?text=" + encodeURIComponent(resumo), "_blank", "noopener");
    });
  }
});
