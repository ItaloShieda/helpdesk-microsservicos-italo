// Tela do HelpDesk. Todo texto vindo da API passa por esc() antes de ir para o HTML,
// para impedir que um título como <script> seja executado (XSS).
"use strict";
const API = "";  // vazio: a tela é servida pelo próprio gateway, que encaminha as rotas
const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (s) => new Date(s).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
const ROTULO = { aberto: "aberto", em_atendimento: "em atendimento", resolvido: "resolvido", fechado: "fechado" };
const PRIORIDADE = { baixa: "baixa", media: "média", alta: "alta", critica: "crítica" };
const AVISO = { ChamadoAberto: "Chamado aberto", ChamadoAtribuido: "Chamado atribuído", ChamadoResolvido: "Chamado resolvido" };
const PAPEL = {
  solicitante: "Solicitante · você vê só os seus chamados",
  tecnico: "Equipe técnica · você vê e atende todos os chamados",
  admin: "Administração · acesso completo",
};
const SERVICOS = { usuarios: "Usuários", inventario: "Inventário", chamados: "Chamados" };

let token = null, eu = null, usuarios = [], ativos = [];
try { token = sessionStorage.getItem("token"); } catch (e) { token = null; }

async function req(metodo, caminho, corpo) {
  const cab = { "Content-Type": "application/json" };
  if (token) cab.Authorization = "Bearer " + token;
  const r = await fetch(API + caminho, { method: metodo, headers: cab, body: corpo ? JSON.stringify(corpo) : undefined });
  const dados = await r.json().catch(() => ({}));
  if (r.status === 401 && caminho !== "/auth/login") { sair(); throw new Error("Sessão expirada. Entre novamente."); }
  if (!r.ok) throw new Error(typeof dados.detail === "string" ? dados.detail : "Dados inválidos (" + r.status + ").");
  return dados;
}

function guardarToken(t) { token = t; try { t ? sessionStorage.setItem("token", t) : sessionStorage.removeItem("token"); } catch (e) {} }
function sair() { guardarToken(null); eu = null; mostrar(false); }
function mostrar(logado) {
  $("tela-login").hidden = logado; $("tela-sistema").hidden = !logado; $("barra").hidden = !logado;
}
const nome = (id) => (usuarios.find((u) => u.id === id) || {}).nome || "—";
const iniciais = (texto) => String(texto || "?").split(" ").filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
const pessoa = (n) => `<span class="pessoa"><span class="avatar mini">${esc(iniciais(n))}</span>${esc(n)}</span>`;
const equipe = () => eu && (eu.perfil === "tecnico" || eu.perfil === "admin");

async function carregar() {
  // Cada parte da tela carrega separada: se um serviço cair, o resto continua aparecendo.
  // Usuários e equipamentos ficam com a última lista que chegou.
  const avisosDeFalha = [];
  const tentar = (caminho, padrao) => req("GET", caminho).catch((e) => { avisosDeFalha.push(e.message); return padrao; });
  eu = await req("GET", "/auth/eu").catch((e) => { if (!eu) throw e; avisosDeFalha.push(e.message); return eu; });
  const [lista, listaAtivos, chamados, painel, avisos] = await Promise.all([
    tentar("/usuarios", usuarios), tentar("/ativos", ativos), tentar("/chamados", []),
    tentar("/chamados/painel", { total: 0, por_status: {}, atrasados: 0 }), tentar("/notificacoes", []),
  ]);
  usuarios = lista; ativos = listaAtivos;

  $("quem").textContent = eu.nome;
  $("avatar").textContent = iniciais(eu.nome);
  $("ola").textContent = `Olá, ${eu.nome.split(" ")[0]}!`;
  $("papel").textContent = PAPEL[eu.perfil] || eu.perfil;

  const ps = painel.por_status;
  $("kpis").innerHTML = [
    ["Total", painel.total, "k-total"], ["Abertos", ps.aberto || 0, "k-aberto"],
    ["Em atendimento", ps.em_atendimento || 0, "k-atendimento"],
    ["Resolvidos", (ps.resolvido || 0) + (ps.fechado || 0), "k-resolvido"],
    ["Atrasados", painel.atrasados, painel.atrasados ? "k-atrasado critico" : "k-atrasado"],
  ].map(([t, v, classe]) => `<div class="kpi ${classe}"><small>${esc(t)}</small><b>${esc(v)}</b></div>`).join("");

  $("contagem").textContent = chamados.length === 1 ? "1 chamado" : `${chamados.length} chamados`;
  const tecnicos = usuarios.filter((u) => u.perfil === "tecnico");
  $("lista").innerHTML = chamados.map((c) => `<tr>
    <td class="num">${esc(c.id)}</td>
    <td><b>${esc(c.titulo)}</b><small>${esc(nome(c.solicitante_id))}</small></td>
    <td><span class="prio p-${esc(c.prioridade)}">${esc(PRIORIDADE[c.prioridade] || c.prioridade)}</span></td>
    <td><span class="pill s-${esc(c.status)}">${esc(ROTULO[c.status])}</span></td>
    <td>${c.tecnico_id ? pessoa(nome(c.tecnico_id)) : '<span class="suave">—</span>'}</td>
    <td class="prazo">${esc(fmt(c.prazo_sla))}</td>
    <td><div class="acoes">${acoes(c, tecnicos)}</div></td></tr>`).join("")
    || '<tr><td colspan="7" class="vazio">Nenhum chamado por aqui.</td></tr>';

  $("avisos").innerHTML = avisos.slice().reverse().slice(0, 6).map((a) =>
    `<div class="aviso a-${esc(a.tipo)}"><b>${esc(AVISO[a.tipo] || a.tipo)}</b><span>${esc(a.mensagem)}</span><small>${esc(fmt(a.criada_em))}</small></div>`).join("")
    || '<p class="vazio">Nenhuma notificação.</p>';

  $("erro").textContent = [...new Set(avisosDeFalha)].join(" ");

  // Mantém o equipamento escolhido ao redesenhar a lista
  const escolhido = $("ativo").value;
  $("ativo").innerHTML = '<option value="">Nenhum</option>' +
    ativos.map((a) => `<option value="${esc(a.id)}">${esc(a.patrimonio)} · ${esc(a.descricao)}</option>`).join("");
  if (ativos.some((a) => String(a.id) === escolhido)) $("ativo").value = escolhido;
}

function acoes(c, tecnicos) {
  const botao = (acao, texto, classe = "") => `<button type="button" class="${classe}" data-acao="${acao}" data-id="${esc(c.id)}">${esc(texto)}</button>`;
  if (equipe() && c.status === "aberto")
    return `<select id="t${esc(c.id)}" aria-label="Técnico">${tecnicos.map((t) => `<option value="${esc(t.id)}">${esc(t.nome)}</option>`).join("")}</select>` + botao("atribuir", "Atribuir");
  if (equipe() && c.status === "em_atendimento") return botao("resolvido", "Resolver");
  if (c.status === "resolvido" && (equipe() || c.solicitante_id === eu.id))
    return botao("fechado", "Fechar") + botao("em_atendimento", "Reabrir", "sec");
  return "";
}

// Mostra o erro no aviso do topo e rola a tela até ele, para a pessoa ver o que aconteceu
function mostrarErro(texto) {
  $("erro").textContent = texto;
  $("erro").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function acao(f) { try { await f(); await carregar(); } catch (e) { mostrarErro(e.message); } }

// Situação dos serviços no topo. Vem do /saude do gateway, que não exige login.
async function atualizarSaude() {
  let servicos = {};
  try { servicos = (await (await fetch(API + "/saude")).json()).servicos || {}; } catch (e) { servicos = {}; }
  $("saude").innerHTML = Object.entries(SERVICOS).map(([chave, rotulo]) => {
    const situacao = servicos[chave] || "sem resposta do gateway";
    return `<span class="servico${situacao === "no ar" ? "" : " fora"}" title="${esc(rotulo)}: ${esc(situacao)}"><i></i>${esc(rotulo)}</span>`;
  }).join("");
}

$("lista").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-acao]");
  if (!b) return;
  const id = Number(b.dataset.id);
  if (b.dataset.acao === "atribuir") acao(() => req("PATCH", `/chamados/${id}/atribuir`, { tecnico_id: Number($("t" + id).value) }));
  else acao(() => req("PATCH", `/chamados/${id}/status`, { status: b.dataset.acao }));
});

$("novo").addEventListener("submit", (e) => {
  e.preventDefault();
  acao(() => req("POST", "/chamados", {
    titulo: $("titulo").value, descricao: $("descricao").value, prioridade: $("prioridade").value,
    ativo_id: $("ativo").value ? Number($("ativo").value) : null,
  }));
});

$("login").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("erro-login").textContent = "";
  try {
    const r = await req("POST", "/auth/login", { email: $("email").value, senha: $("senha").value });
    guardarToken(r.access_token); eu = r.usuario; $("senha").value = "";
  } catch (err) { $("erro-login").textContent = err.message; return; }
  mostrar(true);
  carregar().catch((err) => { $("erro").textContent = err.message; });
});

// Contas de exemplo: um clique preenche o e-mail
document.querySelectorAll(".conta").forEach((b) => b.addEventListener("click", () => {
  $("email").value = b.dataset.email; $("senha").focus();
}));

$("sair").addEventListener("click", sair);

atualizarSaude();
setInterval(atualizarSaude, 5000);
if (token) { mostrar(true); carregar().catch((e) => { $("erro").textContent = e.message; }); } else { mostrar(false); }
