<?php
declare(strict_types=1);

/**
 * Lembretes diários por e-mail (somente linha de comando). Escreve para quem LIGOU os lembretes em "Minha conta".
 *
 *   php -d extension=pdo_sqlite -d extension=sqlite3 -d extension=curl database/enviar-lembretes.php
 *   php ... database/enviar-lembretes.php --dry-run        # só mostra, não envia nem marca
 *   php ... database/enviar-lembretes.php --db=C:/caminho/teste.sqlite
 *
 * Cada pessoa recebe no máximo um e-mail por dia. Sem servidor SMTP configurado, as mensagens viram arquivos .eml
 * em database/outbox/ (nada sai do computador). Para rodar todo dia no Windows: Agendador de Tarefas, uma vez por dia.
 */
if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit('Somente linha de comando.');
}
$opcoes = getopt('', ['db::', 'dry-run']);
if (!empty($opcoes['db'])) {
    putenv('TUTOR_DB_DSN=sqlite:' . $opcoes['db']);
}
$seco = array_key_exists('dry-run', $opcoes);

require __DIR__ . '/../app/config.php';
require __DIR__ . '/../app/db.php';
require __DIR__ . '/../app/auth.php';
require __DIR__ . '/../app/aulas_repo.php';
require __DIR__ . '/../app/progresso.php';
require __DIR__ . '/../app/integracao.php';
require __DIR__ . '/../app/dados.php';
require __DIR__ . '/../app/email.php';

$site = rtrim((string) (getenv('TUTOR_SITE_URL') ?: 'http://127.0.0.1:8090'), '/');
$hoje = date('Y-m-d');
$pdo = db();
$st = $pdo->prepare("SELECT id, nome, email FROM usuarios
                      WHERE lembretes = 1 AND email_verificado = 1 AND ativo = 1 AND papel = 'aluno'
                        AND (ultimo_lembrete IS NULL OR ultimo_lembrete <> :h) ORDER BY id");
$st->execute([':h' => $hoje]);
$alunos = $st->fetchAll();
if ($alunos === []) {
    echo "Ninguém para avisar hoje.\n";
    exit(0);
}

$enviados = 0;
foreach ($alunos as $a) {
    $GLOBALS['tutor_progresso_usuario'] = (int) $a['id'];     // faz as funções de progresso olharem para esta pessoa
    $continuar = aula_para_continuar();
    $prog = progresso_por_area();
    $total = array_sum(array_column($prog, 'total'));
    $feitas = array_sum(array_column($prog, 'feitas'));
    $primeiro = trim((string) strtok((string) $a['nome'], ' '));

    $linhas = ['Olá, ' . ($primeiro !== '' ? $primeiro : 'estudante') . '!', ''];
    $linhas[] = "Seu progresso: $feitas de $total aulas concluídas.";
    if ($continuar !== null) {
        $linhas[] = 'Para hoje: ' . $continuar['titulo'] . ' (' . $continuar['assunto_nome'] . ').';
        $linhas[] = $site . '/aula.php?id=' . (int) $continuar['id'];
    } else {
        $linhas[] = 'Você concluiu todas as aulas publicadas. Parabéns!';
    }
    if (aluno_unico()) {   // instalação local: o plano do app de questões é do dono do computador
        $plano = plano_entre($hoje, date('Y-m-d', strtotime('+1 day')));
        foreach ($plano as $dia => $p) {
            $habs = array_values(array_unique(array_filter(array_column($p['itens'], 'codigo'))));
            if ($habs !== [] || $p['revisao'] > 0) {
                $linhas[] = '';
                $linhas[] = ($dia === $hoje ? 'Plano de hoje' : 'Plano de amanhã') . ' no app de questões: '
                          . ($habs !== [] ? implode(', ', $habs) : '') . ($p['revisao'] > 0 ? ($habs !== [] ? ' e ' : '') . 'revisão de ' . $p['revisao'] . ' questões' : '') . '.';
            }
        }
    }
    $linhas[] = '';
    $linhas[] = 'Para parar de receber estes lembretes, desligue-os em ' . $site . '/conta.php';
    $texto = implode("\n", $linhas) . "\n";
    $assunto = 'Tutor Enem: sua aula de hoje';

    if ($seco) {
        echo "--- para {$a['email']} ---\n$assunto\n\n$texto\n";
        continue;
    }
    try {
        $r = email_enviar((string) $a['email'], $assunto, $texto);
        $pdo->prepare('UPDATE usuarios SET ultimo_lembrete = :h WHERE id = :id')->execute([':h' => $hoje, ':id' => $a['id']]);
        $enviados++;
        echo "{$a['email']}: $r\n";
    } catch (Throwable $e) {
        fwrite(STDERR, "{$a['email']}: falhou (" . $e->getMessage() . ")\n");
    }
}
echo $seco ? "Modo de teste: nada foi enviado.\n" : "Lembretes processados: $enviados de " . count($alunos) . ".\n";
