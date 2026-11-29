"""Serviço de Notificações: grava e mostra os avisos dos chamados.

Não recebe pedidos do serviço de Chamados: lê os eventos que ele publica na
fila (ChamadoAberto, ChamadoAtribuido, ChamadoResolvido) e grava os avisos no
seu próprio banco. "Enviar" é gravar o aviso (simula e-mail ou SMS).
"""
