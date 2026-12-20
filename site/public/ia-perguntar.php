<?php
declare(strict_types=1);
require __DIR__ . '/../app/layout.php';
require_once __DIR__ . '/../app/ia.php';

/** Chat de dúvidas: recebe a pergunta, chama o serviço de IA e devolve JSON. Só POST, com token CSRF. */
exigir_post();
iniciar_sessao(true);
if (!ia_configurada()) {
    ia_json(['ok' => false, 'erro' => 'O chat de dúvidas não está ligado neste site.'], 503);
}
ia_csrf_json();
$uid = ia_usuario_id();
if ($uid === null) {
    ia_json(['ok' => false, 'erro' => 'Entre na sua conta para tirar dúvidas.', 'precisa_entrar' => true], 401);
}
$aula = obter_aula((int) ($_POST['aula_id'] ?? 0), !eh_admin());
if ($aula === null) {
    ia_json(['ok' => false, 'erro' => 'Aula não encontrada.'], 404);
}
$pergunta = trim((string) preg_replace('/\s+/u', ' ', (string) ($_POST['pergunta'] ?? '')));
if (mb_strlen($pergunta) < 3 || mb_strlen($pergunta) > 600) {
    ia_json(['ok' => false, 'erro' => 'Escreva a dúvida com 3 a 600 caracteres.'], 422);
}
if (!ia_dentro_do_limite($uid)) {
    header('Retry-After: ' . (int) config('ia_janela_seg'));
    ia_json(['ok' => false, 'erro' => 'Você fez muitas perguntas em pouco tempo. Aguarde alguns minutos.'], 429);
}
ia_registrar_uso($uid);

$assuntoId = (int) $aula['assunto_id'];
$historico = [];
if (count(preg_split('/\s+/u', $pergunta) ?: []) <= 6) {            // pergunta curta: provavelmente continua a anterior
    foreach (ia_mensagens($uid, $assuntoId, 2) as $m) {
        $historico[] = ['pergunta' => mb_substr((string) $m['pergunta'], 0, 600), 'resposta' => mb_substr((string) $m['resposta'], 0, 3000)];
    }
}
$consentiu = ia_consentiu();
$chaveDoAluno = $consentiu ? ia_chave_do_aluno() : null;
$gastaChaveDoDono = $consentiu && $chaveDoAluno === null;
if ($gastaChaveDoDono && ia_restantes_hoje($uid, false) === 0) {
    ia_json(['ok' => false, 'erro' => ia_msg_limite_diario(), 'limite_diario' => true, 'restantes' => 0], 429);
}
$r = ia_chamar('/ai/perguntar', [
    'pergunta' => $pergunta, 'area' => (string) $aula['area_slug'], 'assunto' => (string) $aula['assunto_slug'],
    'consentimento' => $consentiu, 'historico' => $historico,
], $chaveDoAluno);
if ($r['status'] !== 200 || $r['dados'] === null) {
    if ($r['status'] === 401) {
        error_log('[tutor-enem] o serviço de IA recusou o segredo (TUTOR_IA_TOKEN diferente de TUTOR_AI_TOKEN?)');
    }
    ia_json(['ok' => false, 'erro' => 'O chat de dúvidas está indisponível agora. Tente de novo em instantes; o vídeo e o texto de apoio continuam aqui.'], 502);
}
$d = $r['dados'];
if ($gastaChaveDoDono && (float) ($d['custo_usd'] ?? 0) > 0 && ia_limite_diario_vale($uid, false)) {
    ia_registrar_uso_diario($uid);                 // só chamada que o serviço cobrou entra na conta do dia
}
$saida = ['ok' => true, 'tipo' => (string) ($d['tipo'] ?? 'erro')];
$restantes = $gastaChaveDoDono ? ia_restantes_hoje($uid, false) : null;
if ($restantes !== null) {
    $saida['restantes'] = $restantes;
}
foreach (['resposta', 'fontes', 'origem', 'rotulo', 'modelo', 'precisa_consentimento', 'opcoes', 'erro', 'citadas', 'sugestoes'] as $campo) {
    if (array_key_exists($campo, $d)) {
        $saida[$campo] = $d[$campo];
    }
}
if ($saida['tipo'] === 'bloqueada') {
    // Tentativa de desviar o professor-IA (injeção de prompt): não fica no histórico (não vai para conversas futuras) e conta como 5 usos,
    // então quem insiste esbarra no limite de perguntas em poucas tentativas. O texto do aluno não é registrado no log.
    for ($i = 0; $i < 4; $i++) {
        ia_registrar_uso($uid);
    }
    error_log('[tutor-enem] ia: pedido bloqueado pelos guardrails (usuario ' . $uid . ')');
}
// Só dúvidas de estudo (respondidas ou recusadas por falta de base) entram no histórico; bloqueios, fora do escopo e saudações não.
if (in_array($saida['tipo'], ['resposta', 'recusa'], true) && is_string($d['resposta'] ?? null)) {
    $saida['mensagem_id'] = ia_gravar($uid, $assuntoId, (string) $aula['area_slug'], $pergunta, $d);
}
ia_json($saida);
