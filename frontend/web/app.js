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
const SERVICOS = { usuarios: "Usuários", inventario: "Inventário", chamados: "Chamados", notificacoes: "Notificações" };

const PERFIL = { solicitante: "Solicitante", tecnico: "Técnico", admin: "Administrador" };

let token = null, eu = null, usuarios = [], ativos = [], notificacoes = [], todos = [], tecnicos = [], aba = "todos";
try { token = sessionStorage.getItem("token"); aba = sessionStorage.getItem("aba") || "todos"; } catch (e) { token = null; }

// ---------- abas de chamados ----------

const naoConcluido = (c) => c.status === "aberto" || c.status === "em_atendimento";
const atrasado = (c) => naoConcluido(c) && new Date(c.prazo_sla) < new Date();
const FILTROS = {
  todos: { titulo: "Todos os chamados", vazio: "Nenhum chamado por aqui.", f: () => true },
  atrasados: { titulo: "Chamados atrasados", vazio: "Nenhum chamado atrasado.", f: atrasado },
  andamento: { titulo: "Chamados em andamento", vazio: "Nenhum chamado em andamento.", f: naoConcluido },
  concluidos: { titulo: "Chamados concluídos", vazio: "Nenhum chamado concluído ainda.", f: (c) => !naoConcluido(c) },
};

function celulasBasicas(c) {
  return `<td class="num">${esc(c.id)}</td>
    <td><button type="button" class="link-chamado" data-detalhe="${esc(c.id)}">${esc(c.titulo)}</button><small>${esc(nome(c.solicitante_id))}</small></td>
    <td><span class="prio p-${esc(c.prioridade)}">${esc(PRIORIDADE[c.prioridade] || c.prioridade)}</span></td>
    <td><span class="pill s-${esc(c.status)}">${esc(ROTULO[c.status])}</span></td>`;
}
const celulaPrazo = (c) => `<td class="prazo">${esc(fmt(c.prazo_sla))}${atrasado(c) ? '<span class="tag-atraso">atrasado</span>' : ""}</td>`;

function desenharLista() {
  const filtro = FILTROS[aba] || FILTROS.todos;
  const lista = todos.filter(filtro.f);
  $("titulo-lista").textContent = filtro.titulo;
  $("contagem").textContent = lista.length === 1 ? "1 chamado" : `${lista.length} chamados`;
  $("lista").innerHTML = lista.map((c) => `<tr>${celulasBasicas(c)}
    <td>${c.tecnico_id ? pessoa(nome(c.tecnico_id)) : '<span class="suave">—</span>'}</td>
    ${celulaPrazo(c)}
    <td><div class="acoes">${acoes(c, tecnicos)}</div></td></tr>`).join("")
    || `<tr><td colspan="7" class="vazio">${esc(filtro.vazio)}</td></tr>`;
  document.querySelectorAll("#abas [data-aba]").forEach((b) => {
    const f = FILTROS[b.dataset.aba];
    if (f) b.querySelector("span").textContent = todos.filter(f.f).length;
  });
}

function mostrarAba(nome) {
  aba = nome;
  try { sessionStorage.setItem("aba", nome); } catch (e) {}
  document.querySelectorAll("#abas [data-aba]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.aba === nome)));
  $("painel-chamados").hidden = !FILTROS[nome];
  $("painel-graficos").hidden = nome !== "graficos";
  $("painel-perfil").hidden = nome !== "perfil";
  $("painel-inventario").hidden = nome !== "inventario";
  $("painel-usuarios").hidden = nome !== "usuarios";
  desenharLista();
}

// ---------- gráficos (barras horizontais em SVG, uma cor só) ----------

function barras(id, titulo, itens) {
  const max = Math.max(1, ...itens.map(([, v]) => v));
  const alturaLinha = 36, rotulo = 140, comprimento = 300, w = rotulo + comprimento + 44, h = itens.length * alturaLinha;
  const linhas = itens.map(([texto, valor], i) => {
    const y = i * alturaLinha + 10, tam = (valor / max) * comprimento;
    // ponta da barra arredondada; o lado do eixo fica reto
    const barra = tam > 0 ? `<path class="g-barra" d="M${rotulo} ${y}h${Math.max(tam - 4, 0)}a4 4 0 0 1 4 4v8a4 4 0 0 1 -4 4h${-Math.max(tam - 4, 0)}z"/>` : "";
    return `<g class="g-linha"><title>${esc(texto)}: ${esc(valor)}</title>
      <rect class="g-alvo" x="0" y="${y - 8}" width="${w}" height="${alturaLinha}"/>
      <text class="g-rotulo" x="${rotulo - 12}" y="${y + 12}" text-anchor="end">${esc(texto)}</text>
      ${barra}<text class="g-numero" x="${rotulo + tam + 8}" y="${y + 12}">${esc(valor)}</text></g>`;
  }).join("");
  $(id).innerHTML = `<svg class="grafico" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(titulo)}">
    <line class="g-eixo" x1="${rotulo}" y1="0" x2="${rotulo}" y2="${h}"/>${linhas}</svg>`;
}

function desenharGraficos() {
  const conta = (f) => todos.filter(f).length;
  barras("g-status", "Chamados por status", Object.entries(ROTULO).map(([s, r]) => [r[0].toUpperCase() + r.slice(1), conta((c) => c.status === s)]));
  barras("g-prioridade", "Chamados por prioridade", ["critica", "alta", "media", "baixa"]
    .map((p) => [PRIORIDADE[p][0].toUpperCase() + PRIORIDADE[p].slice(1), conta((c) => c.prioridade === p)]));
  barras("g-tecnico", "Chamados por técnico", [...tecnicos.map((t) => [t.nome, conta((c) => c.tecnico_id === t.id)]),
    ["Sem técnico", conta((c) => !c.tecnico_id)]]);
  barras("g-prazo", "Prazo dos chamados não concluídos", [["Dentro do prazo", conta((c) => naoConcluido(c) && !atrasado(c))], ["Atrasados", conta(atrasado)]]);
}

// ---------- inventário ----------

const TIPO = { computador: "Computador", notebook: "Notebook", impressora: "Impressora", rede: "Rede", outro: "Outro" };

function desenharInventario() {
  // filtro por setor: as opções saem dos setores que existem
  const filtro = $("filtro-setor"), setor = filtro.value;
  const setores = [...new Set(ativos.map((a) => a.setor))].sort();
  filtro.innerHTML = '<option value="">Todos os setores</option>' + setores.map((s) => `<option>${esc(s)}</option>`).join("");
  filtro.value = setores.includes(setor) ? setor : "";
  const lista = ativos.filter((a) => !filtro.value || a.setor === filtro.value);
  $("contagem-ativos").textContent = lista.length === 1 ? "1 equipamento" : `${lista.length} equipamentos`;
  $("lista-ativos").innerHTML = lista.map((a) => `<tr><td class="num">${esc(a.id)}</td><td><b>${esc(a.patrimonio)}</b></td>
    <td>${esc(TIPO[a.tipo] || a.tipo)}</td><td>${esc(a.descricao)}</td><td>${esc(a.setor)}</td></tr>`).join("")
    || '<tr><td colspan="5" class="vazio">Nenhum equipamento (ou o Inventário está fora do ar).</td></tr>';
  document.querySelector('#abas [data-aba="inventario"] span').textContent = ativos.length;
  // o cadastro só aparece para quem pode cadastrar
  $("novo-ativo").hidden = !equipe();
  $("aviso-ativo").hidden = equipe();
}

// ---------- usuários (só administradores) ----------

function desenharUsuarios() {
  const admin = eu && eu.perfil === "admin";
  $("aba-usuarios").hidden = !admin;
  if (!admin) { if (aba === "usuarios") mostrarAba("todos"); return; }
  $("contagem-usuarios").textContent = usuarios.length === 1 ? "1 usuário" : `${usuarios.length} usuários`;
  $("lista-usuarios").innerHTML = usuarios.map((u) => `<tr><td class="num">${esc(u.id)}</td><td>${pessoa(u.nome)}</td>
    <td>${esc(PERFIL[u.perfil] || u.perfil)}</td></tr>`).join("");
  document.querySelector('#abas [data-aba="usuarios"] span').textContent = usuarios.length;
}

// ---------- detalhe do chamado e comentários ----------

let detalheId = null;

async function abrirDetalhe(id) {
  try {
    desenharDetalhe(await req("GET", `/chamados/${id}`));
    $("msg-comentario").textContent = "";
    if (!$("detalhe").open) $("detalhe").showModal();
  } catch (e) { mostrarErro(e.message); }
}

function desenharDetalhe(c) {
  detalheId = c.id;
  const ativo = ativos.find((a) => a.id === c.ativo_id);
  $("detalhe-numero").textContent = `Chamado #${c.id}`;
  $("detalhe-titulo").textContent = c.titulo;
  $("detalhe-info").innerHTML = [
    ["Status", `<span class="pill s-${esc(c.status)}">${esc(ROTULO[c.status])}</span>`],
    ["Prioridade", `<span class="prio p-${esc(c.prioridade)}">${esc(PRIORIDADE[c.prioridade] || c.prioridade)}</span>`],
    ["Solicitante", esc(nome(c.solicitante_id))],
    ["Técnico", c.tecnico_id ? esc(nome(c.tecnico_id)) : "—"],
    ["Equipamento", c.ativo_id ? esc(ativo ? `${ativo.patrimonio} · ${ativo.descricao}` : `#${c.ativo_id}`) : "Nenhum"],
    ["Aberto em", esc(fmt(c.criado_em))],
    ["Prazo (SLA)", esc(fmt(c.prazo_sla)) + (atrasado(c) ? '<span class="tag-atraso">atrasado</span>' : "")],
  ].map(([rotulo, valor]) => `<div><small>${esc(rotulo)}</small><span>${valor}</span></div>`).join("");
  $("detalhe-descricao").textContent = c.descricao;
  $("comentarios").innerHTML = c.comentarios.map((m) => `<div class="comentario">
      <div>${pessoa(nome(m.autor_id))}<small>${esc(fmt(m.criado_em))}</small></div><p>${esc(m.texto)}</p></div>`).join("")
    || '<p class="vazio">Nenhum comentário ainda.</p>';
  $("form-comentario").hidden = c.status === "fechado";
  $("comentario-fechado").hidden = c.status !== "fechado";
}

// ---------- meu perfil ----------

function desenharPerfil() {
  $("perfil-avatar").textContent = iniciais(eu.nome);
  $("perfil-nome").textContent = eu.nome;
  $("perfil-email").textContent = eu.email || "";
  $("perfil-perfil").textContent = PERFIL[eu.perfil] || eu.perfil;
  // técnico: os chamados atribuídos a ele; os outros perfis: os chamados que abriram
  const ehTecnico = eu.perfil === "tecnico";
  const meus = todos.filter((c) => (ehTecnico ? c.tecnico_id : c.solicitante_id) === eu.id);
  $("perfil-titulo-lista").textContent = ehTecnico ? "Chamados atribuídos a mim" : "Chamados que eu abri";
  $("perfil-kpis").innerHTML = [
    ["Meus chamados", meus.length, "k-total"], ["Em andamento", meus.filter(naoConcluido).length, "k-atendimento"],
    ["Concluídos", meus.filter((c) => !naoConcluido(c)).length, "k-resolvido"],
    ["Atrasados", meus.filter(atrasado).length, meus.some(atrasado) ? "k-atrasado critico" : "k-atrasado"],
  ].map(([t, v, classe]) => `<div class="kpi ${classe}"><small>${esc(t)}</small><b>${esc(v)}</b></div>`).join("");
  $("perfil-lista").innerHTML = meus.map((c) => `<tr>${celulasBasicas(c)}${celulaPrazo(c)}</tr>`).join("")
    || '<tr><td colspan="5" class="vazio">Nenhum chamado seu ainda.</td></tr>';
}

async function req(metodo, caminho, corpo) {
  const cab = { "Content-Type": "application/json" };
  if (token) cab.Authorization = "Bearer " + token;
  const r = await fetch(API + caminho, { method: metodo, headers: cab, body: corpo ? JSON.stringify(corpo) : undefined });
  const dados = await r.json().catch(() => ({}));
  if (r.status === 401 && caminho !== "/auth/login") { sair(); throw new Error("Sessão expirada. Entre novamente."); }
  const detalhe = Array.isArray(dados.detail)
    ? dados.detail.map((d) => String(d.msg || "").replace(/^Value error, /, "")).join(" ") : dados.detail;
  if (!r.ok) throw new Error(typeof detalhe === "string" && detalhe ? detalhe : "Dados inválidos (" + r.status + ").");
  return dados;
}

function guardarToken(t) { token = t; try { t ? sessionStorage.setItem("token", t) : sessionStorage.removeItem("token"); } catch (e) {} }
// Ao sair, apaga as listas guardadas: a próxima pessoa não vê os dados de quem saiu
function sair() { guardarToken(null); eu = null; usuarios = []; ativos = []; notificacoes = []; mostrar(false); }
function mostrar(logado) {
  $("tela-login").hidden = logado; $("tela-sistema").hidden = !logado; $("barra").hidden = !logado;
}
const nome = (id) => (usuarios.find((u) => u.id === id) || {}).nome || "—";
const iniciais = (texto) => String(texto || "?").split(" ").filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
const pessoa = (n) => `<span class="pessoa"><span class="avatar mini">${esc(iniciais(n))}</span>${esc(n)}</span>`;
const equipe = () => eu && (eu.perfil === "tecnico" || eu.perfil === "admin");

async function carregar() {
  // Cada parte da tela carrega separada: se um serviço cair, o resto continua aparecendo.
  // Usuários, equipamentos e notificações ficam com a última lista que chegou.
  const avisosDeFalha = [];
  const tentar = (caminho, padrao) => req("GET", caminho).catch((e) => { avisosDeFalha.push(e.message); return padrao; });
  eu = await req("GET", "/auth/eu").catch((e) => { if (!eu) throw e; avisosDeFalha.push(e.message); return eu; });
  const [lista, listaAtivos, chamados, painel, avisos] = await Promise.all([
    tentar("/usuarios", usuarios), tentar("/ativos", ativos), tentar("/chamados", []),
    tentar("/chamados/painel", { total: 0, por_status: {}, atrasados: 0 }), tentar("/notificacoes", notificacoes),
  ]);
  usuarios = lista; ativos = listaAtivos; notificacoes = avisos;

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

  todos = chamados;
  tecnicos = usuarios.filter((u) => u.perfil === "tecnico");
  desenharLista();
  desenharGraficos();
  desenharPerfil();
  desenharInventario();
  desenharUsuarios();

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
  const lista = Object.entries(SERVICOS).map(([chave, rotulo]) => [rotulo, servicos[chave] || "sem resposta do gateway"]);
  $("saude").innerHTML = lista.map(([rotulo, situacao]) =>
    `<span class="servico${situacao === "no ar" ? "" : " fora"}"><i></i>${esc(rotulo)}<small>${esc(situacao)}</small></span>`).join("");
  // No topo fica só um resumo: verde se tudo está no ar; vermelho com a contagem se algo caiu
  const fora = lista.filter(([, situacao]) => situacao !== "no ar").length;
  $("saude-resumo").className = fora ? "fora" : "";
  $("saude-resumo").innerHTML = `<i></i>${fora ? `${fora} ${fora === 1 ? "serviço fora" : "serviços fora"}` : "Serviços"}`;
}

// Clicar no título de um chamado (na lista ou no perfil) abre o detalhe
["lista", "perfil-lista"].forEach((id) => $(id).addEventListener("click", (e) => {
  const d = e.target.closest("[data-detalhe]");
  if (d) abrirDetalhe(Number(d.dataset.detalhe));
}));
$("fechar-detalhe").addEventListener("click", () => $("detalhe").close());
$("detalhe").addEventListener("close", () => carregar().catch(() => {}));

$("form-comentario").addEventListener("submit", async (e) => {
  e.preventDefault();
  const msg = $("msg-comentario");
  msg.className = "msg-senha"; msg.textContent = "";
  try {
    await req("POST", `/chamados/${detalheId}/comentarios`, { texto: $("comentario-texto").value });
    e.target.reset();
    desenharDetalhe(await req("GET", `/chamados/${detalheId}`));
  } catch (err) { msg.textContent = err.message; msg.classList.add("falha"); }
});

$("novo-usuario").addEventListener("submit", async (e) => {
  e.preventDefault();
  const msg = $("msg-usuario");
  msg.className = "msg-senha"; msg.textContent = "";
  try {
    const novo = await req("POST", "/usuarios", {
      nome: $("usuario-nome").value, email: $("usuario-email").value,
      perfil: $("usuario-perfil").value, senha: $("usuario-senha").value,
    });
    e.target.reset();
    msg.textContent = `Usuário ${novo.nome} cadastrado. Já pode entrar com o e-mail e a senha inicial.`; msg.classList.add("ok");
    await carregar();
  } catch (err) { msg.textContent = err.message; msg.classList.add("falha"); }
});

$("filtro-setor").addEventListener("change", desenharInventario);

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

$("abas").addEventListener("click", (e) => {
  const b = e.target.closest("[data-aba]");
  if (b) mostrarAba(b.dataset.aba);
});

$("form-senha").addEventListener("submit", async (e) => {
  e.preventDefault();
  const msg = $("msg-senha");
  msg.className = "msg-senha"; msg.textContent = "";
  try {
    await req("PATCH", "/auth/senha", { senha_atual: $("senha-atual").value, senha_nova: $("senha-nova").value });
    e.target.reset(); msg.textContent = "Senha alterada com sucesso."; msg.classList.add("ok");
  } catch (err) { msg.textContent = err.message; msg.classList.add("falha"); }
});

$("novo-ativo").addEventListener("submit", async (e) => {
  e.preventDefault();
  const msg = $("msg-ativo");
  msg.className = "msg-senha"; msg.textContent = "";
  try {
    const novo = await req("POST", "/ativos", {
      patrimonio: $("ativo-patrimonio").value, tipo: $("ativo-tipo").value,
      descricao: $("ativo-descricao").value, setor: $("ativo-setor").value,
    });
    e.target.reset();
    msg.textContent = `Equipamento ${novo.patrimonio} cadastrado.`; msg.classList.add("ok");
    await carregar();
  } catch (err) { msg.textContent = err.message; msg.classList.add("falha"); }
});

mostrarAba(FILTROS[aba] || ["graficos", "perfil", "inventario", "usuarios"].includes(aba) ? aba : "todos");

atualizarSaude();
setInterval(atualizarSaude, 5000);
if (token) { mostrar(true); carregar().catch((e) => { $("erro").textContent = e.message; }); } else { mostrar(false); }
