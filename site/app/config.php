<?php
declare(strict_types=1);

/**
 * Configuração. Valores padrão para desenvolvimento (SQLite em database/tutor.sqlite).
 * Para produção, crie app/config.local.php (fora do controle de versão) retornando um array
 * com as chaves abaixo, ou defina variáveis de ambiente. NUNCA coloque senhas neste arquivo.
 *
 * Exemplo de app/config.local.php para MySQL:
 *   return ['db_dsn' => 'mysql:host=localhost;dbname=tutor_enem;charset=utf8mb4',
 *           'db_user' => 'usuario_do_app', 'db_pass' => '...'];
 */
/** Fuso do aluno: datas como "hoje" e "amanhã" não podem virar o dia às 21h por causa do UTC. */
date_default_timezone_set((string) (getenv('TUTOR_TZ') ?: 'America/Sao_Paulo'));

function config(string $chave, mixed $padrao = null): mixed
{
    static $cfg = null;
    if ($cfg === null) {
        // 1) valores padrão
        $base = [
            'db_dsn'               => 'sqlite:' . dirname(__DIR__) . '/database/tutor.sqlite',
            'db_user'              => null,
            'db_pass'              => null,
            'base_path'            => '',
            // Um aluno por instalação (uso local, como o app de questões). Em hospedagem pública, defina
            // TUTOR_ALUNO_UNICO=0: o progresso compartilhado e o painel pessoal ficam desligados.
            'aluno_unico'          => true,
            'cronograma_data_enem' => '2027-11-07',   // ESTIMATIVA (primeiro domingo de novembro): o aluno troca quando o Inep publicar o edital
            // Endereço do app de questões (Python) e o banco dele, lido só para leitura no painel.
            'app_url'              => 'http://127.0.0.1:8000/',
            'app_db'               => dirname(__DIR__, 2) . '/data/db/tutor.db',
            // Login com Google (OpenID Connect). Só liga quando o ID e a chave existem. A chave NUNCA vai neste arquivo:
            // use variáveis de ambiente ou app/config.local.php (fora do Git). Os endereços abaixo só mudam em teste.
            'google_client_id'     => '',
            'google_client_secret' => '',
            'google_redirect_uri'  => '',
            'google_auth_url'      => 'https://accounts.google.com/o/oauth2/v2/auth',
            'google_token_url'     => 'https://oauth2.googleapis.com/token',
            'google_issuer'        => 'https://accounts.google.com',
            // Atrás de um túnel (Tailscale Funnel, ngrok) o PHP enxerga http, mas a pessoa usa https: ligue para o cookie ser Secure.
            'forcar_https'         => false,
            // Cadastro com e-mail e senha (além do Google). Desligue com TUTOR_CADASTRO_SENHA=0.
            'cadastro_senha'       => true,
            // E-mail de contato do responsável, mostrado na política de privacidade (obrigatória para publicar o login do Google).
            'contato_email'        => '',
            // Certificados para falar HTTPS com o Google. No Windows o PHP costuma vir sem eles; o bundle do Git serve.
            'ca_bundle'            => '',
            // Lembretes por e-mail (opcional). Sem servidor SMTP, as mensagens viram arquivos em database/outbox/.
            'smtp_host'            => '',
            'smtp_port'            => 587,
            'smtp_usuario'         => '',
            'smtp_senha'           => '',
            'smtp_seguranca'       => 'starttls',   // starttls | tls | nenhuma (só em teste)
            'smtp_remetente'       => '',
            // IA do site (D37): o serviço Python (scripts/serve_ai.py) responde as dúvidas. Sem ia_url e ia_token, o chat não aparece.
            'ia_url'               => '',            // ex.: http://127.0.0.1:8788
            'ia_token'             => '',            // o mesmo segredo de TUTOR_AI_TOKEN do serviço
            'ia_limite_perguntas'  => 20,            // por pessoa, dentro da janela
            'ia_janela_seg'        => 900,
            'ia_limite_diario'     => 30,             // chamadas pagas ao modelo, por pessoa, nas últimas 24 h (0 = sem limite); só vale para quem usa a chave do dono
            // "Usar a minha conta" (OpenRouter, OAuth com PKCE): desligado por padrão. Precisa de um segredo para cifrar a chave do aluno.
            'ia_conta_propria'     => false,
            'ia_cofre_segredo'     => '',
            'openrouter_auth_url'  => 'https://openrouter.ai/auth',
            'openrouter_keys_url'  => 'https://openrouter.ai/api/v1/auth/keys',
            'sessao_ociosa_seg'    => 7200,   // encerra a sessão após 2 h sem atividade
            'login_max_tentativas' => 5,      // por e-mail, dentro da janela
            'login_janela_seg'     => 900,    // 15 min
            'questoes_modo'        => 'auto', // auto (o app local, se ligado; senão as questões do site) | interno | app | nenhum
        ];
        // 2) arquivo local (fora do Git): pode mudar qualquer chave
        $local = [];
        $arquivo = __DIR__ . '/config.local.php';
        if (getenv('TUTOR_SEM_CONFIG_LOCAL') !== '1' && is_file($arquivo)) {   // o marcador existe para os testes
            $extra = require $arquivo;
            if (is_array($extra)) {
                $local = $extra;
            }
        }
        // 3) variáveis de ambiente, quando definidas, VENCEM o arquivo (assim um script ou um teste sempre manda no que roda)
        $ambiente = [
            'db_dsn' => 'TUTOR_DB_DSN', 'db_user' => 'TUTOR_DB_USER', 'db_pass' => 'TUTOR_DB_PASS',
            'app_url' => 'TUTOR_APP_URL', 'app_db' => 'TUTOR_APP_DB',
            'google_client_id' => 'TUTOR_GOOGLE_CLIENT_ID', 'google_client_secret' => 'TUTOR_GOOGLE_CLIENT_SECRET',
            'google_redirect_uri' => 'TUTOR_GOOGLE_REDIRECT_URI', 'google_auth_url' => 'TUTOR_GOOGLE_AUTH_URL',
            'google_token_url' => 'TUTOR_GOOGLE_TOKEN_URL', 'google_issuer' => 'TUTOR_GOOGLE_ISSUER',
            'contato_email' => 'TUTOR_CONTATO_EMAIL', 'ca_bundle' => 'TUTOR_CA_BUNDLE',
            'smtp_host' => 'TUTOR_SMTP_HOST', 'smtp_usuario' => 'TUTOR_SMTP_USUARIO', 'smtp_senha' => 'TUTOR_SMTP_SENHA',
            'smtp_seguranca' => 'TUTOR_SMTP_SEGURANCA', 'smtp_remetente' => 'TUTOR_SMTP_REMETENTE',
            'ia_url' => 'TUTOR_IA_URL', 'ia_token' => 'TUTOR_IA_TOKEN', 'ia_limite_diario' => 'TUTOR_IA_LIMITE_DIARIO', 'cronograma_data_enem' => 'TUTOR_DATA_ENEM',
            'ia_cofre_segredo' => 'TUTOR_IA_COFRE', 'questoes_modo' => 'TUTOR_QUESTOES', 'openrouter_auth_url' => 'TUTOR_OPENROUTER_AUTH_URL',
            'openrouter_keys_url' => 'TUTOR_OPENROUTER_KEYS_URL',
        ];
        $env = [];
        foreach ($ambiente as $k => $nome) {
            $v = getenv($nome);
            if ($v !== false && $v !== '') {
                $env[$k] = $v;
            }
        }
        if (($v = getenv('TUTOR_BASE_PATH')) !== false && $v !== '') {
            $env['base_path'] = rtrim($v, '/');
        }
        if (($v = getenv('TUTOR_SMTP_PORT')) !== false && (int) $v > 0) {
            $env['smtp_port'] = (int) $v;
        }
        if (($v = getenv('TUTOR_ALUNO_UNICO')) !== false && $v !== '') {
            $env['aluno_unico'] = $v !== '0';          // atenção: '0' é falso em PHP, então não dá para usar ?: aqui
        }
        if (($v = getenv('TUTOR_CADASTRO_SENHA')) !== false && $v !== '') {
            $env['cadastro_senha'] = $v !== '0';
        }
        if (($v = getenv('TUTOR_IA_CONTA_PROPRIA')) !== false && $v !== '') {
            $env['ia_conta_propria'] = $v === '1';
        }
        if (($v = getenv('TUTOR_FORCAR_HTTPS')) !== false && $v !== '') {
            $env['forcar_https'] = $v === '1';
        }
        $cfg = array_merge($base, $local, $env);
    }
    return $cfg[$chave] ?? $padrao;
}

/** Monta um caminho do site (respeita a pasta-base, se o site não estiver na raiz). */
function u(string $caminho = ''): string
{
    return config('base_path') . '/' . ltrim($caminho, '/');
}
