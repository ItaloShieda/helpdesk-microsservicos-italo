// Tema claro/escuro. Este arquivo é carregado no <head>, antes de a página ser
// desenhada, para que ela já apareça no tema certo (sem "piscar").
// A escolha fica salva no navegador; sem escolha salva, segue o tema do sistema.
"use strict";
(function () {
  const raiz = document.documentElement;
  let salvo = null;
  try { salvo = localStorage.getItem("tema"); } catch (e) { salvo = null; }
  const sistemaEscuro = window.matchMedia("(prefers-color-scheme: dark)").matches;
  raiz.dataset.tema = salvo === "claro" || salvo === "escuro" ? salvo : (sistemaEscuro ? "escuro" : "claro");

  document.addEventListener("DOMContentLoaded", function () {
    const botao = document.getElementById("tema");
    const mostrar = function () {
      const escuro = raiz.dataset.tema === "escuro";
      botao.setAttribute("aria-checked", String(escuro));
      botao.title = escuro ? "Mudar para o tema claro" : "Mudar para o tema escuro";
    };
    mostrar();
    botao.addEventListener("click", function () {
      raiz.dataset.tema = raiz.dataset.tema === "escuro" ? "claro" : "escuro";
      try { localStorage.setItem("tema", raiz.dataset.tema); } catch (e) { /* sem armazenamento: vale só nesta visita */ }
      mostrar();
    });
  });
})();
