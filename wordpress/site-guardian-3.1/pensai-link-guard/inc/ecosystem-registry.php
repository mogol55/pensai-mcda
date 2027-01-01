<?php
/** PENSAI Ecosystem Registry 1.0: registro documentale locale, senza I/O remoto o decisioni. */
if (!defined('ABSPATH')) { exit; }

const PENSAI_ER_VERSION = '1.0.0';
const PENSAI_ER_SHA256 = '134074fac000c613ab58014838b1081e6ceadea8778fa1a19f5a4182e9827bb1';
const PENSAI_ER_REPO = 'https://github.com/mogol55/pensai-mcda';
const PENSAI_ER_RC4 = 'b0a36cf064c6aa9053db14c8f15e8e5838156aaa';
const PENSAI_ER_MAX_BYTES = 65536;

function pensai_er_groups() {
    return array('motore'=>'Motore e candidati','prodotti'=>'Prodotti e adattatori','conoscenza'=>'Conoscenza e terminologia','governance'=>'Governance consultiva','navigazione'=>'Navigazione documentale','portale'=>'Portale e antiregressione');
}
function pensai_er_statuses() {
    return array('CONGELATO'=>'Congelato','CONSOLIDATO'=>'Consolidato','PILOTA'=>'Pilota locale','SPERIMENTALE'=>'Sperimentale','CANDIDATO'=>'Candidato');
}
function pensai_er_gates() {
    return array('NON_ATTESTATO'=>'Non attestato / non determinato','APERTO'=>'Aperto — riesame necessario','BLOCCATO'=>'Bloccato — non pubblicare/distribuire');
}
function pensai_er_exact($value,$keys) {
    return is_array($value)&&count($value)===count($keys)&&!array_diff_key($value,array_fill_keys($keys,true));
}
function pensai_er_list($value) {
    return is_array($value)&&array_values($value)===$value;
}
function pensai_er_text($value,$max) {
    return is_string($value)&&strlen($value)>0&&strlen($value)<=$max&&preg_match('//u',$value)===1&&!preg_match('/[\x00-\x1F\x7F<>\x{202A}-\x{202E}\x{2066}-\x{2069}]/u',$value);
}
function pensai_er_date($value) {
    return is_string($value)&&preg_match('/^(\d{4})-(\d{2})-(\d{2})$/D',$value,$m)===1&&checkdate((int)$m[2],(int)$m[3],(int)$m[1]);
}
/** Validazione del formato, non della maturità dichiarata, né dell'efficacia delle evidenze. */
function pensai_er_validate($data) {
    if (!pensai_er_exact($data,array('schema','version','observed_on','repository','scope','records'))||
        $data['schema']!=='pensai-ecosystem-registry-1'||$data['version']!==PENSAI_ER_VERSION||
        $data['repository']!=='mogol55/pensai-mcda'||$data['scope']!=='PUBLIC_DOCUMENTARY_SNAPSHOT'||
        !pensai_er_date($data['observed_on'])||!pensai_er_list($data['records'])||count($data['records'])<1||count($data['records'])>64) { return false; }
    $ids=array(); $groups=pensai_er_groups(); $states=pensai_er_statuses(); $gates=pensai_er_gates(); $rc4=false;
    foreach ($data['records'] as $r) {
        if (!pensai_er_exact($r,array('id','group','name','branch','commit','status','gate','note','refs'))||
            !is_string($r['id'])||preg_match('/^[a-z][a-z0-9_]{0,39}$/D',$r['id'])!==1||isset($ids[$r['id']])||
            !is_string($r['group'])||!isset($groups[$r['group']])||!pensai_er_text($r['name'],120)||
            !is_string($r['branch'])||preg_match('~^[A-Za-z0-9][A-Za-z0-9._/-]{0,119}$~D',$r['branch'])!==1||
            !is_string($r['commit'])||preg_match('/^[a-f0-9]{40}$/D',$r['commit'])!==1||
            !is_string($r['status'])||!isset($states[$r['status']])||
            !is_string($r['gate'])||!isset($gates[$r['gate']])||!pensai_er_text($r['note'],750)||
            !pensai_er_list($r['refs'])||count($r['refs'])>8) { return false; }
        $ids[$r['id']]=true;
        if ($r['id']==='rc4') {
            if ($r['group']!=='motore'||$r['branch']!=='security/rc4-candidate'||$r['commit']!==PENSAI_ER_RC4||$r['status']!=='CONGELATO'||$r['gate']!=='NON_ATTESTATO') { return false; }
            $rc4=true;
        } elseif ($r['group']==='motore'&&$r['status']!=='CANDIDATO') { return false; }
        $seen=array();
        foreach ($r['refs'] as $ref) {
            if (!pensai_er_exact($ref,array('kind','number'))||!in_array($ref['kind'],array('pr','issue'),true)||
                !is_int($ref['number'])||$ref['number']<1||$ref['number']>100000000) { return false; }
            $key=$ref['kind'].':'.$ref['number']; if (isset($seen[$key])) { return false; } $seen[$key]=true;
        }
    }
    return $rc4;
}
/** Lettura limitata del solo artefatto distribuito con il plugin; nessun upload, opzione o richiesta HTTP. */
function pensai_er_load() {
    static $done=false, $data=null;
    if ($done) { return $data; }
    $done=true;
    $path=__DIR__.'/ecosystem-registry.json';
    if (!is_file($path)||is_link($path)||!is_readable($path)) { return null; }
    $bytes=@file_get_contents($path,false,null,0,PENSAI_ER_MAX_BYTES+1);
    if (!is_string($bytes)||strlen($bytes)>PENSAI_ER_MAX_BYTES||!hash_equals(PENSAI_ER_SHA256,hash('sha256',$bytes))) { return null; }
    $decoded=json_decode($bytes,true,16);
    if (json_last_error()!==JSON_ERROR_NONE||!pensai_er_validate($decoded)) { return null; }
    $data=$decoded; return $data;
}
function pensai_er_commit_url($sha) {
    return PENSAI_ER_REPO.'/tree/'.$sha;
}
function pensai_er_ref_url($ref) {
    return PENSAI_ER_REPO.($ref['kind']==='pr'?'/pull/':'/issues/').$ref['number'];
}
/** Solo testo e link HTTPS al repository fisso; zero HTML proveniente dal JSON. */
function pensai_er_render($data) {
    if (!is_array($data)||!pensai_er_validate($data)) { return '<p>Registro documentale non disponibile: verifica di integrità o formato non riuscita. Nessuna attestazione.</p>'; }
    $statuses=pensai_er_statuses(); $gates=pensai_er_gates();
    ob_start(); ?>
    <section class="pensai-ecosystem-registry" aria-label="PENSAI Ecosystem Registry">
      <h2>PENSAI Ecosystem Registry <?php echo esc_html($data['version']); ?></h2>
      <p><strong>Riferimenti GitHub osservati il <?php echo esc_html($data['observed_on']); ?>.</strong> I commit sono identificatori versionati; maturità e gate sono stati documentali dichiarati, non una verifica del comportamento dei progetti. Questa fotografia non si aggiorna automaticamente e non attesta lo stato attuale del repository.</p>
      <p>RC4 è l’unico motore decisionale di riferimento. Nessuna voce del registro calcola punteggi, genera un PASS o autorizza azioni. Un gate non attestato resta tale.</p>
      <?php foreach (pensai_er_groups() as $group=>$label) :
          $rows=array_filter($data['records'],function($record) use ($group) { return $record['group']===$group; });
          if (!$rows) { continue; } ?>
        <h3><?php echo esc_html($label); ?></h3>
        <dl>
        <?php foreach ($rows as $record) : ?>
          <dt><strong><?php echo esc_html($record['name']); ?></strong> — <?php echo esc_html($statuses[$record['status']]); ?></dt>
          <dd style="margin-bottom:1em">
            <p><strong>Gate documentale:</strong> <?php echo esc_html($gates[$record['gate']]); ?>. <?php echo esc_html($record['note']); ?></p>
            <p><a href="<?php echo esc_url(pensai_er_commit_url($record['commit'])); ?>">GitHub — commit <?php echo esc_html(substr($record['commit'],0,12)); ?></a> · Ramo osservato: <code><?php echo esc_html($record['branch']); ?></code>
            <?php foreach ($record['refs'] as $ref) : ?> · <a href="<?php echo esc_url(pensai_er_ref_url($ref)); ?>"><?php echo esc_html(($ref['kind']==='pr'?'PR #':'Issue #').$ref['number']); ?></a><?php endforeach; ?></p>
          </dd>
        <?php endforeach; ?>
        </dl>
      <?php endforeach; ?>
      <p>Per le evoluzioni, consultare le fonti originali e svolgere una nuova verifica. Il rischio residuo deve tendere a zero; non è dichiarato nullo. La responsabilità finale rimane umana.</p>
    </section>
    <?php return ob_get_clean();
}
function pensai_er_shortcode($atts=array(),$content=null,$tag='') {
    // Solo su PENSAI.EU; nessun attributo cambia i dati, i link o il perimetro.
    if (!pensai_lg_is_pensai()) { return ''; }
    return pensai_er_render(pensai_er_load());
}
add_shortcode('pensai_ecosystem_registry','pensai_er_shortcode');

function pensai_er_admin_menu() {
    add_management_page('PENSAI Ecosystem Registry','PENSAI Ecosystem Registry','manage_options','pensai-ecosystem-registry','pensai_er_admin_screen');
}
add_action('admin_menu','pensai_er_admin_menu');
function pensai_er_admin_screen() {
    if (!current_user_can('manage_options')) { return; }
    ?><div class="wrap"><h1>PENSAI Ecosystem Registry <?php echo esc_html(PENSAI_ER_VERSION); ?></h1>
    <p><a href="<?php echo esc_url(admin_url('tools.php?page=pensai-link-guard')); ?>">Torna a PENSAI Site Guardian</a></p>
    <?php if (!pensai_lg_is_pensai()) { echo '<p>Registro disattivato su questo dominio.</p></div>'; return; }
    $data=pensai_er_load(); ?>
    <p><strong>Modalità:</strong> sola lettura. Nessuna richiesta HTTP automatica, cron, token GitHub, modifica di contenuti o promozione di baseline. L'installazione aggiorna l'inventario Guardian; verificare il delta prima di ogni nuova pubblicazione.</p>
    <?php if (!$data) : ?>
      <div class="notice notice-error"><p>Registro non verificabile: pubblicazione sospesa. Controllare il pacchetto ufficiale; non rigenerare l’impronta per aggirare il controllo.</p></div>
    <?php else : ?>
      <p><strong>Integrità locale:</strong> SHA-256 corrispondente al pacchetto (non firma o prova di autenticità). <code><?php echo esc_html(PENSAI_ER_SHA256); ?></code></p>
      <p>Voci documentali: <?php echo esc_html((string)count($data['records'])); ?>. Prima di pubblicare: revisionare le fonti e il caso RC4, creare o scegliere una pagina manualmente e inserire il blocco Shortcode <code>[pensai_ecosystem_registry]</code>. Nessuna pagina, menu o voce viene creata dal plugin. Il contenuto e il codice aggiornato resteranno rilevabili dal confronto antiregressione.</p>
      <p>Aggiornamenti del registro solo mediante nuova fotografia versionata, revisione umana e rilascio del pacchetto; non si importano silenziosamente i dati da rami mutabili.</p>
    <?php endif; echo pensai_er_render($data); ?></div><?php
}
