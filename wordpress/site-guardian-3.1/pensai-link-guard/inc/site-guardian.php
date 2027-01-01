<?php
/** Adattatore amministrativo RC4; non implementa scoring, gate o autorizzazioni operative. */
if ( ! defined('ABSPATH') ) { exit; }

const PENSAI_SG_VERSION = '3.1.0';
const PENSAI_SG_HISTORY = 'pensai_sg_cases_v2';
const PENSAI_SG_LOCK = 'pensai_sg_lock_v2';
const PENSAI_SG_MAX_RECORD_BYTES = 1000000;
const PENSAI_SG_MAX_CASES = 20;
// Impronte della policy congelata, ottenute dal motore RC4 originale; non sono firme.
const PENSAI_SG_SCORING_POLICY_SHA = 'ce7fc1c63d27a1103f31898e0d3b5cae3b633e6534d8a6efffd937544ee76b2e';
const PENSAI_SG_GOVERNANCE_POLICY_SHA = 'e249afcd49c1495755181a38c94152e80ca99a94346097fc8fdb647efab2ab91';

function pensai_sg_admin_menu() {
    add_management_page('PENSAI Site Guardian','PENSAI Site Guardian','manage_options','pensai-link-guard','pensai_sg_screen');
}
add_action('admin_menu','pensai_sg_admin_menu');

function pensai_sg_cpu_urls() {
    return array('https://github.com/mogol55/pensai-mcda/tree/main/operational/hf_demo','https://github.com/mogol55/pensai-mcda/blob/main/operational/hf_demo/Dockerfile');
}

/** Verifiche locali: nessuna richiesta HTTP né crawling del contenuto. */
function pensai_sg_check_item( $item ) {
    $url = isset($item->url) ? (string) $item->url : '';
    $id = pensai_lg_legacy_id($url);
    $map = pensai_lg_legacy_map();
    if ( $id && ! pensai_lg_id_is_live($id) ) {
        if ( 207 === $id ) { return array('kind'=>'legacy_remove','detail'=>'Riferimento Pubblicazioni da nascondere','canonical'=>'','demo'=>false); }
        if ( isset($map[$id]) ) {
            $target = pensai_lg_target($map[$id][1]);
            if ( $target ) { return array('kind'=>'legacy_fixable','detail'=>'ID storico: Link Guard corregge la visualizzazione','canonical'=>$target['url'],'demo'=>'demo'===$map[$id][1]); }
        }
        return array('kind'=>'missing','detail'=>'ID non corrispondente a una pagina pubblicata','canonical'=>'','demo'=>false);
    }
    if ( '' === $url || '#' === $url || '#' === substr($url,0,1) ) { return array('kind'=>'anchor','detail'=>'Ancora o separatore; nessun esito HTTP','canonical'=>'','demo'=>false); }
    $parts = wp_parse_url($url);
    if ( ! is_array($parts) || isset($parts['user']) || isset($parts['pass']) || isset($parts['port']) ) { return array('kind'=>'unknown','detail'=>'Indirizzo da verificare manualmente','canonical'=>'','demo'=>false); }
    if ( (isset($parts['scheme']) && ! in_array(strtolower($parts['scheme']),array('http','https'),true)) || (isset($parts['host']) && ! pensai_lg_same_host($parts['host'])) ) { return array('kind'=>'external','detail'=>'Servizio o indirizzo esterno; non interrogato','canonical'=>'','demo'=>false); }
    // Un separatore assoluto con frammento non è necessariamente una pagina rotta.
    if ( (isset($parts['fragment']) && '' === trim((string)($parts['path']??''),'/')) || (empty($parts['path']) && empty($parts['query'])) ) { return array('kind'=>'anchor','detail'=>'Ancora della homepage; da verificare a vista','canonical'=>'','demo'=>false); }
    $object_id=0;
    if ( 'post_type' === ($item->type??'') && isset($item->object_id) ) {
        $object_id=(int)$item->object_id;
        $post=get_post($object_id);
        if ( ! ($post instanceof WP_Post) || 'publish' !== $post->post_status ) { return array('kind'=>'missing','detail'=>'Oggetto del menu non pubblicato','canonical'=>'','demo'=>false); }
    } elseif ( $id ) { $object_id=$id; }
    else {
        // url_to_postid è una risoluzione WordPress, non un test HTTP.
        $absolute=isset($parts['host']) ? $url : home_url('/'.ltrim($url,'/'));
        $object_id=(int)url_to_postid($absolute);
    }
    if ( $object_id ) {
        $post=get_post($object_id);
        if ( $post instanceof WP_Post && 'publish' === $post->post_status && '' === (string)$post->post_password ) {
            $permalink=get_permalink($post);
            $safe=is_string($permalink) && pensai_lg_same_host(wp_parse_url($permalink,PHP_URL_HOST)) ? $permalink : '';
            return array('kind'=>'published','detail'=>'Oggetto pubblicato nel database (HTTP non verificato)','canonical'=>$safe,'demo'=>'page'===$post->post_type && 'demo'===$post->post_name);
        }
        if ( $post instanceof WP_Post && 'publish' === $post->post_status ) { return array('kind'=>'unknown','detail'=>'Oggetto protetto: verifica manuale','canonical'=>'','demo'=>false); }
        return array('kind'=>'missing','detail'=>'Oggetto non pubblicato','canonical'=>'','demo'=>false);
    }
    return array('kind'=>'unknown','detail'=>'Non risolto come post o pagina (può essere un archivio o una rotta valida)','canonical'=>'','demo'=>false);
}

function pensai_sg_scan() {
    $counts=array('published'=>0,'legacy_fixable'=>0,'legacy_remove'=>0,'missing'=>0,'unknown'=>0,'external'=>0,'anchor'=>0,'duplicates'=>0,'core_missing'=>0,'cpu_links'=>0,'primary_assigned'=>0,'demo_menu'=>0,'truncated'=>0,'menu_items'=>0);
    $rows=array(); $seen=array();
    $locations=get_nav_menu_locations();
    $menu_id=isset($locations['primary']) ? (int)$locations['primary'] : 0;
    $counts['primary_assigned']=$menu_id ? 1:0;
    $items=$menu_id ? wp_get_nav_menu_items($menu_id) : array();
    if ( ! is_array($items) ) { $items=array(); }
    if ( count($items)>500 ) { $counts['truncated']=1; $items=array_slice($items,0,500); }
    foreach ( $items as $item ) {
        $r=pensai_sg_check_item($item);
        $counts[$r['kind']]++;
        $counts['menu_items']++;
        if ( $r['demo'] ) { $counts['demo_menu']=1; }
        if ( $r['canonical'] ) {
            $key=untrailingslashit($r['canonical']);
            if ( isset($seen[$key]) ) { $counts['duplicates']++; $r['detail'].=' · possibile duplicazione'; }
            $seen[$key]=true;
        }
        $rows[]=array('label'=>isset($item->title)?wp_html_excerpt(wp_strip_all_tags((string)$item->title),140,'…'):'Voce menu','kind'=>$r['kind'],'detail'=>$r['detail']);
    }
    $core=array('demo','metodo','risolvo-2','progetti-2','servizi-esterni-e-dati','contatti');
    $core_status=array();
    foreach ( $core as $slug ) {
        $target=pensai_lg_target($slug);
        $core_status[$slug]=(bool)$target;
        if ( ! $target ) { $counts['core_missing']++; }
    }
    $cpu=array_fill_keys(pensai_sg_cpu_urls(),false);
    // Controllo dei veri href salvati; il testo Markdown non costituisce un link HTML.
    $demo=get_page_by_path('demo',OBJECT,'page');
    if ( $demo instanceof WP_Post && 'publish'===$demo->post_status && ''===(string)$demo->post_password && class_exists('WP_HTML_Tag_Processor') ) {
        $raw=(string)get_post_field('post_content',$demo->ID,'raw');
        if ( strlen($raw)<=2000000 ) {
            $processor=new WP_HTML_Tag_Processor($raw);
            while ( $processor->next_tag('A') ) {
                $href=$processor->get_attribute('href');
                if ( is_string($href) && array_key_exists($href,$cpu) ) { $cpu[$href]=true; }
            }
        } else { $counts['truncated']=1; }
    }
    $counts['cpu_links']=count(array_filter($cpu));
    return array('counts'=>$counts,'rows'=>$rows,'core'=>$core_status,'cpu'=>$cpu,'at'=>gmdate('c'));
}

function pensai_sg_check_admin( $nonce_action ) {
    if ( ! current_user_can('manage_options') || ! pensai_lg_is_pensai() || 'POST'!==strtoupper((string)($_SERVER['REQUEST_METHOD']??'')) ) { wp_die('Operazione non autorizzata.'); }
    check_admin_referer($nonce_action);
}
function pensai_sg_history() {
    $value=get_option(PENSAI_SG_HISTORY,array());
    return is_array($value)?$value:array();
}
function pensai_sg_lock() {
    if ( add_option(PENSAI_SG_LOCK,time(),'',false) ) { return true; }
    $when=(int)get_option(PENSAI_SG_LOCK,0);
    if ( $when && time()-$when>120 ) { delete_option(PENSAI_SG_LOCK); return add_option(PENSAI_SG_LOCK,time(),'',false); }
    return false;
}
function pensai_sg_save( $items ) {
    // Solo registro dedicato del plugin; nessuna modifica a contenuti o menu.
    if (count($items)>PENSAI_SG_MAX_CASES) { return false; }
    return update_option(PENSAI_SG_HISTORY,$items,false) || get_option(PENSAI_SG_HISTORY,array())===$items;
}
function pensai_sg_back( $notice ) {
    wp_safe_redirect(add_query_arg(array('page'=>'pensai-link-guard','sg_notice'=>$notice),admin_url('tools.php')));
    exit;
}
function pensai_sg_post_text( $key ) {
    return isset($_POST[$key]) && is_string($_POST[$key]) ? sanitize_text_field(wp_unslash($_POST[$key])):'';
}
function pensai_sg_uuid( $id ) { return is_string($id) && (bool)preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/iD',$id); }

/** Il contratto è quello nativo di RC4. I valori ignoti non vengono stimati dal plugin. */
function pensai_sg_make_draft( $scan,$case_id,$deadline,$priority,$custom='' ) {
    $raw=file_get_contents(__DIR__.'/rc4-draft.json');
    $draft=is_string($raw)?json_decode($raw,true):null;
    if ( ! is_array($draft) || 'pensai-mcda-0.2'!==($draft['version']??'') || !isset($draft['policy']['criteria'],$draft['alternatives'],$draft['case']) ) { return new WP_Error('sg_template','Modello RC4 non disponibile.'); }
    $c=$scan['counts'];
    $draft['case']['title']='PENSAI.EU - Site Guardian SG-'.$case_id;
    $draft['case']['deadline']=$deadline;
    $draft['case']['priority']=$priority;
    $keep=array();
    foreach ( $draft['alternatives'] as $alt ) {
        switch ($alt['id']) {
            case 'A_MENU':
                if (!$c['primary_assigned'] || !$c['demo_menu'] || $c['legacy_fixable']+$c['legacy_remove']+$c['missing']>0) {
                    $alt['source']=sprintf('Inventario WordPress: ID storici correggibili %d; da nascondere %d; oggetti non pubblicati %d; menu assegnato %d; Demo nel menu %d. Non è verifica HTTP.', $c['legacy_fixable'],$c['legacy_remove'],$c['missing'],$c['primary_assigned'],$c['demo_menu']); $keep[]=$alt;
                } break;
            case 'B_CPU':
                if ($c['cpu_links']<2) { $alt['source']=sprintf('Controllo editor Demo: %d di 2 collegamenti CPU HTML esatti rilevati. Verificare anche sul sito pubblico.', $c['cpu_links']); $keep[]=$alt; } break;
            case 'C_VERIFY':
                if ($c['unknown']+$c['duplicates']+$c['core_missing']+$c['truncated']>0) { $alt['source']=sprintf('Diagnostica locale: riferimenti non risolti %d; duplicazioni possibili %d; pagine chiave non pubbliche %d; scansione incompleta %d. Verifica umana necessaria.',$c['unknown'],$c['duplicates'],$c['core_missing'],$c['truncated']);$keep[]=$alt; } break;
            case 'D_POSTCHECK': $alt['source']='Collaudo pubblico da effettuare: navigazione, pagine chiave, demo e accessibilità. Nessuna prova HTTP o disponibilità GPU attestata.'; $keep[]=$alt; break;
            case 'E_NONE': $alt['source']='Alternativa di non intervento e monitoraggio; benefici e rischi non ancora valutati.'; $keep[]=$alt; break;
            case 'F_CUSTOM': if (''!==$custom) { $alt['name']=$custom; $alt['source']='Proposta amministrativa non verificata; non contiene attestazioni.'; $keep[]=$alt; } break;
        }
    }
    $draft['alternatives']=$keep;
    return $draft;
}

function pensai_sg_export() {
    pensai_sg_check_admin('pensai_sg_export');
    $deadline=pensai_sg_post_text('deadline'); $priority=pensai_sg_post_text('priority');
    $reviewed=pensai_sg_post_text('confirm_export');
    $date=DateTimeImmutable::createFromFormat('!Y-m-d',$deadline);
    if ( '1'!==$reviewed || !$date || $date->format('Y-m-d')!==$deadline || $deadline<wp_date('Y-m-d') || !in_array($priority,array('LOW','MEDIUM','HIGH','CRITICAL'),true) ) { wp_die('Conferma, priorità o scadenza non valide.'); }
    $custom=pensai_sg_post_text('custom_action');
    if ( strlen($custom)>500 ) { wp_die('Alternativa aggiuntiva troppo lunga.'); }
    $custom=wp_html_excerpt($custom,160,'');
    if (count(pensai_sg_history())>=PENSAI_SG_MAX_CASES) { wp_die('Registro pieno. Archivia e conserva i casi prima di svuotarlo.'); }
    $scan=pensai_sg_scan(); $id=wp_generate_uuid4();
    $ar=null;
    if ('1'===pensai_sg_post_text('ar_context')) {
        $ar=pensai_sg_ar_export_context();
        if (is_wp_error($ar)) { wp_die(esc_html($ar->get_error_message())); }
        $custom='Riesaminare e ripristinare selettivamente dopo verifica e backup';
    }
    $draft=pensai_sg_make_draft($scan,$id,$deadline,$priority,$custom);
    if ($ar && !is_wp_error($draft)) {
        $draft['case']['objective']='Valutare le variazioni di PENSAI.EU rispetto allo stato di riferimento, minimizzare il rischio residuo e preservare la reversibilità. Nessuna autorizzazione automatica.';
        foreach ($draft['alternatives'] as &$alternative) {
            $alternative['source'].=' '.pensai_sg_ar_context_text($ar);
        }
        unset($alternative);
    }
    if ( is_wp_error($draft) ) { wp_die('Impossibile creare la bozza RC4.'); }
    $json=wp_json_encode($draft,JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES);
    if ( !is_string($json) || strlen($json)>PENSAI_SG_MAX_RECORD_BYTES ) { wp_die('Bozza non valida o troppo grande.'); }
    $names=array(); foreach ($draft['alternatives'] as $alt) { $names[$alt['id']]=$alt['name']; }
    $weights=array(); foreach ($draft['policy']['criteria'] as $criterion) { $weights[$criterion['key']]=$criterion['weight']; }
    $case=array('id'=>$id,'state'=>array('title'=>$draft['case']['title'],'objective'=>$draft['case']['objective'],'deadline'=>$deadline,'priority'=>$priority),'names'=>$names,'weights'=>$weights,'policy_version'=>$draft['policy']['version'],'minimum_score'=>$draft['policy']['minimum_score'],'draft_sha256'=>hash('sha256',$json),'created'=>gmdate('c'),'before'=>$scan['counts'],'decision'=>null,'reviews'=>array(),'postchecks'=>array());
    if ($ar) { $case['antiregression']=$ar; }
    if ( !pensai_sg_lock() ) { wp_die('Registro momentaneamente occupato. Riprova.'); }
    $saved=false;
    try { $history=pensai_sg_history(); $history=array($id=>$case)+$history; $saved=pensai_sg_save($history); } finally { delete_option(PENSAI_SG_LOCK); }
    if (!$saved) { wp_die('Registro non salvato: nessuna bozza restituita.'); }
    nocache_headers();
    header('Content-Type: application/json; charset=utf-8');
    header('Content-Disposition: attachment; filename="PENSAI-SG-'.$id.'.json"');
    header('X-Content-Type-Options: nosniff');
    echo $json; exit;
}
add_action('admin_post_pensai_sg_export','pensai_sg_export');

function pensai_sg_unit( $v ) { return (is_int($v)||is_float($v)) && is_finite((float)$v) && $v>=0 && $v<=1; }
function pensai_sg_sha( $v ) { return is_string($v) && (bool)preg_match('/^[a-f0-9]{64}$/D',$v); }
function pensai_sg_invalid() { return new WP_Error('sg_result_invalid','Esito non coerente con il caso esportato o non conforme ai controlli richiesti.'); }

/** Controllo di forma e collegamento al caso: non autentica l'audit e non ricalcola punteggi. */
function pensai_sg_validate_record( $r,$case ) {
    if ( !is_array($r) ) { return pensai_sg_invalid(); }
    foreach (array('normalized_state','weights','options','options_eligible','diagnostic','via_unica','actions','non_fare','signals','metadata','output_formatted') as $key) { if (!isset($r[$key]) || !is_array($r[$key])) { return pensai_sg_invalid(); } }
    foreach ($case['state'] as $k=>$v) { if (($r['normalized_state'][$k]??null)!==$v) { return pensai_sg_invalid(); } }
    if (count($r['normalized_state'])!==count($case['state']) || count($r['weights'])!==count($case['weights'])) { return pensai_sg_invalid(); }
    foreach ($case['weights'] as $k=>$v) { if (!isset($r['weights'][$k]) || !pensai_sg_unit($r['weights'][$k]) || abs((float)$r['weights'][$k]-(float)$v)>0.00000001) { return pensai_sg_invalid(); } }
    $m=$r['metadata']; $d=$r['diagnostic']; $v=$r['via_unica']; $f=$r['output_formatted'];
    if (($m['algorithm_version']??'')!=='PENSAI_RISOLVO_2.1' || ($m['software_version']??'')!=='0.2.0rc4' || ($m['governance_version']??'')!=='0.2.1' || ($m['scoring_version']??'')!=='pensai-mcda-0.2' || ($m['rust_verification']??'')!=='MATCHED' || ($m['execution_authorized']??null)!==false || ($m['scope']??'')!=='formal_decision_support_only' || ($m['evidence_verification']??'')!=='DECLARED_ATTESTATIONS_ONLY') { return pensai_sg_invalid(); }
    if (!pensai_sg_uuid($m['request_id']??null) || !is_string($m['timestamp']??null) || strlen($m['timestamp'])>80 || ($m['policy_sha256']??null)!==PENSAI_SG_GOVERNANCE_POLICY_SHA || ($m['scoring_policy_sha256']??null)!==PENSAI_SG_SCORING_POLICY_SHA || ($m['policy_version']??null)!==$case['policy_version'] || !pensai_sg_unit($m['minimum_score']??null) || abs((float)$m['minimum_score']-(float)$case['minimum_score'])>0.00000001) { return pensai_sg_invalid(); }
    if (!isset($m['audit']) || !is_array($m['audit']) || !pensai_sg_sha($m['audit']['head']??null) || !is_int($m['audit']['sequence']??null) || $m['audit']['sequence']<1) { return pensai_sg_invalid(); }
    if (($d['version']??'')!=='pensai-mcda-0.2' || ($d['policy_version']??null)!==$case['policy_version'] || ($d['policy_sha256']??null)!==$m['scoring_policy_sha256'] || ($d['governance']??'')!=='formal_gates_applied' || !pensai_sg_unit($d['minimum_score']??null) || abs((float)$d['minimum_score']-(float)$case['minimum_score'])>0.00000001) { return pensai_sg_invalid(); }
    $eligible=array(); foreach ($r['options_eligible'] as $option_id) { if (!is_string($option_id)||!isset($case['names'][$option_id])||isset($eligible[$option_id])) { return pensai_sg_invalid(); } $eligible[$option_id]=true; }
    if (count($r['options'])!==count($case['names'])) { return pensai_sg_invalid(); }
    $options=array();
    foreach ($r['options'] as $option) {
        if (!is_array($option) || !is_string($option['id']??null) || !isset($case['names'][$option['id']]) || isset($options[$option['id']]) || ($option['label']??null)!==$case['names'][$option['id']] || !is_bool($option['eligible']??null) || $option['eligible']!==isset($eligible[$option['id']]) || !array_key_exists('score',$option) || ($option['score']!==null&&!pensai_sg_unit($option['score'])) || !is_array($option['gates']??null)) { return pensai_sg_invalid(); }
        foreach (array('logic','ethics','safety','feasibility','uncertainty','revisability','evidence') as $gate) { if (!in_array($option['gates'][$gate]??null,array('PASS','FAIL','UNKNOWN'),true) || ($option['eligible'] && $option['gates'][$gate]!=='PASS')) { return pensai_sg_invalid(); } }
        foreach (array('risk_level','confidence') as $key) { if (!array_key_exists($key,$option)||($option[$key]!==null&&!pensai_sg_unit($option[$key]))) { return pensai_sg_invalid(); } }
        $options[$option['id']]=$option;
    }
    $status=$v['status']??'';
    if (!in_array($status,array('ASTENSIONE','RACCOMANDAZIONE','APPROVAZIONE_UMANA_RICHIESTA'),true) || !array_key_exists('option_id',$v) || !array_key_exists('selected_option_id',$f) || ($f['status']??null)!==$status || $f['selected_option_id']!==$v['option_id']) { return pensai_sg_invalid(); }
    $winner=$v['option_id'];
    foreach (array('score','confidence','risk_level') as $k) { if (!array_key_exists($k,$v)||($v[$k]!==null&&!pensai_sg_unit($v[$k]))) { return pensai_sg_invalid(); } }
    if ('ASTENSIONE'===$status) { if ($winner!==null || $v['score']!==null) { return pensai_sg_invalid(); } }
    else {
        if (!is_string($winner)||!isset($eligible[$winner],$options[$winner])||!pensai_sg_unit($v['score'])||!pensai_sg_unit($options[$winner]['score'])||abs((float)$v['score']-(float)$options[$winner]['score'])>0.00000001) { return pensai_sg_invalid(); }
        foreach (array('confidence','risk_level') as $k) { if (!pensai_sg_unit($v[$k])||!pensai_sg_unit($options[$winner][$k])||abs((float)$v[$k]-(float)$options[$winner][$k])>0.00000001) { return pensai_sg_invalid(); } }
    }
    return array('status'=>$status,'winner'=>$winner,'score'=>$v['score'],'confidence'=>$v['confidence'],'risk_level'=>$v['risk_level'],'request_id'=>$m['request_id'],'engine_timestamp'=>$m['timestamp'],'audit_sequence'=>$m['audit']['sequence'],'audit_head'=>$m['audit']['head'],'policy_hash'=>$m['scoring_policy_sha256'],'rust'=>'MATCHED','execution_authorized'=>false,'integrity_scope'=>'STRUCTURE_AND_CASE_ONLY');
}

function pensai_sg_import() {
    pensai_sg_check_admin('pensai_sg_import');
    $id=pensai_sg_post_text('case_id');
    if (!pensai_sg_uuid($id)||'1'!==pensai_sg_post_text('confirm_import')||!isset($_FILES['record'])||!is_array($_FILES['record'])) { wp_die('Seleziona un caso e conferma l’importazione.'); }
    $file=$_FILES['record'];
    if (UPLOAD_ERR_OK!==($file['error']??null)||!is_string($file['tmp_name']??null)||!is_uploaded_file($file['tmp_name'])) { wp_die('Caricamento non valido.'); }
    $raw=file_get_contents($file['tmp_name'],false,null,0,PENSAI_SG_MAX_RECORD_BYTES+1);
    if (!is_string($raw)||strlen($raw)>PENSAI_SG_MAX_RECORD_BYTES) { wp_die('File troppo grande o illeggibile.'); }
    $r=json_decode($raw,true,64);
    if (JSON_ERROR_NONE!==json_last_error()||!is_array($r)) { wp_die('JSON non valido.'); }
    // Il file resta temporaneo: si salva solo un riepilogo strutturale e l'impronta SHA-256.
    if (!pensai_sg_lock()) { wp_die('Registro occupato. Riprova.'); }
    $notice='import_error';
    try {
        $history=pensai_sg_history();
        if (isset($history[$id]) && empty($history[$id]['decision'])) {
            $summary=pensai_sg_validate_record($r,$history[$id]);
            if (!is_wp_error($summary)) {
                $duplicate=false;
                foreach ($history as $entry) { if (($entry['decision']['request_id']??null)===$summary['request_id']) { $duplicate=true; break; } }
                if (!$duplicate) { $summary['sha256']=hash('sha256',$raw); $summary['imported_at']=gmdate('c'); $history[$id]['decision']=$summary; if (pensai_sg_save($history)) { $notice='imported'; } }
            }
        }
    } finally { delete_option(PENSAI_SG_LOCK); }
    pensai_sg_back($notice);
}
add_action('admin_post_pensai_sg_import','pensai_sg_import');

function pensai_sg_review() {
    pensai_sg_check_admin('pensai_sg_review');
    $id=pensai_sg_post_text('case_id'); $choice=pensai_sg_post_text('review');
    if (!pensai_sg_uuid($id)||!in_array($choice,array('APPROVATO_DA_UMANO','SOSPESO','RIFIUTATO'),true)||'1'!==pensai_sg_post_text('confirm_review')) { wp_die('Revisione non valida.'); }
    if (!pensai_sg_lock()) { wp_die('Registro occupato. Riprova.'); }
    $notice='review_error';
    try {
        $history=pensai_sg_history();
        if (!empty($history[$id]['decision']) && count($history[$id]['reviews'])<20 && !('APPROVATO_DA_UMANO'===$choice && !pensai_sg_ar_can_approve($history[$id]))) {
            $history[$id]['reviews'][]=array('at'=>gmdate('c'),'status'=>$choice,'execution_authorized'=>false);
            if (pensai_sg_save($history)) { $notice='reviewed'; }
        }
    } finally { delete_option(PENSAI_SG_LOCK); }
    pensai_sg_back($notice);
}
add_action('admin_post_pensai_sg_review','pensai_sg_review');

function pensai_sg_postcheck() {
    pensai_sg_check_admin('pensai_sg_postcheck');
    $id=pensai_sg_post_text('case_id'); $choice=pensai_sg_post_text('postcheck');
    if (!pensai_sg_uuid($id)||!in_array($choice,array('DA_VERIFICARE','RISOLTO_DICHIARATO','NON_RISOLTO_DICHIARATO'),true)||'1'!==pensai_sg_post_text('confirm_postcheck')) { wp_die('Post-check non valido.'); }
    $scan=pensai_sg_scan();
    $entry=pensai_sg_history()[$id]??null; $ar_postcheck=null;
    if (!empty($entry['antiregression'])) { $ar_postcheck=pensai_sg_ar_postcheck_context($entry); }
    if (!pensai_sg_lock()) { wp_die('Registro occupato. Riprova.'); }
    $notice='postcheck_error';
    try {
        $history=pensai_sg_history();
        if (!empty($history[$id]['reviews']) && count($history[$id]['postchecks'])<20) {
            $check=array('at'=>gmdate('c'),'status'=>$choice,'counts'=>$scan['counts'],'scope'=>'WORDPRESS_DATABASE_ONLY');
            if ($ar_postcheck && isset($entry['reviews']) && $entry['reviews']===$history[$id]['reviews']) { $check['antiregression']=$ar_postcheck; $check['review_count']=count($history[$id]['reviews']); }
            $history[$id]['postchecks'][]=$check;
            if (pensai_sg_save($history)) { $notice='postchecked'; }
        }
    } finally { delete_option(PENSAI_SG_LOCK); }
    pensai_sg_back($notice);
}
add_action('admin_post_pensai_sg_postcheck','pensai_sg_postcheck');

/** Esporta tutti i riepiloghi prima dell'eventuale cancellazione esplicita. */
function pensai_sg_export_history() {
    pensai_sg_check_admin('pensai_sg_export_history');
    $payload=array('version'=>PENSAI_SG_VERSION,'scope'=>'SUMMARY_ONLY_UNVERIFIED_ORIGIN','exported_at'=>gmdate('c'),'cases'=>pensai_sg_history());
    $json=wp_json_encode($payload,JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES);
    if (!is_string($json)) { wp_die('Impossibile esportare il registro.'); }
    nocache_headers();
    header('Content-Type: application/json; charset=utf-8');
    header('Content-Disposition: attachment; filename="PENSAI-SG-registro-'.gmdate('Ymd-His').'.json"');
    header('X-Content-Type-Options: nosniff');
    echo $json; exit;
}
add_action('admin_post_pensai_sg_export_history','pensai_sg_export_history');

/** Rimuove esplicitamente solo il registro plugin, mai i contenuti del sito. */
function pensai_sg_clear() {
    pensai_sg_check_admin('pensai_sg_clear');
    if ('1'!==pensai_sg_post_text('confirm_clear')) { wp_die('Conferma mancante.'); }
    if (!pensai_sg_lock()) { wp_die('Registro occupato. Riprova.'); }
    try { delete_option(PENSAI_SG_HISTORY); } finally { delete_option(PENSAI_SG_LOCK); }
    pensai_sg_back('cleared');
}
add_action('admin_post_pensai_sg_clear','pensai_sg_clear');

function pensai_sg_number( $value ) { return $value===null?'—':(is_numeric($value)?number_format_i18n((float)$value,3):'—'); }
function pensai_sg_screen() {
    if (!current_user_can('manage_options')) { return; }
    $active=pensai_lg_is_pensai();
    $notices=array('imported'=>'Esito registrato. Revisione umana ancora necessaria; nessuna esecuzione autorizzata.','import_error'=>'Importazione rifiutata. Verifica caso, versione, stato MATCHED, dati e impronta; un risultato già importato non viene sostituito.','reviewed'=>'Revisione registrata. Nessuna azione è stata eseguita.','review_error'=>'Revisione non ammessa: esito assente, limite di registrazioni, astensione o rischio residuo nullo/non stimato per un caso antiregressione, oppure errore di salvataggio.','postchecked'=>'Post-check locale registrato.','postcheck_error'=>'Post-check non registrato: occorre una revisione umana e un registro non pieno (max 20 post-check).','cleared'=>'Registro del plugin svuotato. I contenuti del sito sono invariati.');
    $notice=isset($_GET['sg_notice'])&&is_string($_GET['sg_notice'])?sanitize_key(wp_unslash($_GET['sg_notice'])):'';
    ?>
    <div class="wrap">
      <h1>PENSAI Site Guardian <?php echo esc_html(PENSAI_SG_VERSION); ?></h1>
      <p><strong><?php echo esc_html($active?'Link Guard attivo su PENSAI.EU':'Protezione inattiva: dominio diverso da pensai.eu'); ?></strong> · RC4 esterno, nessun calcolo decisionale nel plugin.</p>
      <?php if (isset($notices[$notice])) : ?><div class="notice <?php echo esc_attr(substr($notice,-6)==='_error'?'notice-error':'notice-info'); ?>"><p><?php echo esc_html($notices[$notice]); ?></p></div><?php endif; ?>
      <?php if (!$active) : ?><p>Questo plugin è configurato esclusivamente per pensai.eu.</p></div><?php return; endif; ?>
      <p><a class="button button-secondary" href="<?php echo esc_url(admin_url('tools.php?page=pensai-ecosystem-registry')); ?>">Apri PENSAI Ecosystem Registry 1.0</a> — registro GitHub in sola lettura.</p>
      <?php $scan=pensai_sg_scan(); $c=$scan['counts']; $history=pensai_sg_history(); pensai_sg_ar_screen($history); ?>
      <h2>1. Diagnostica del sito</h2>
      <p>Controllo locale del database al <?php echo esc_html($scan['at']); ?> (UTC). Nessuna richiesta HTTP: la diagnosi non certifica la raggiungibilità pubblica o gli esiti delle demo.</p>
      <table class="widefat striped" style="max-width:900px"><tbody>
      <?php foreach (array('menu_items'=>'Voci del menu analizzate','published'=>'Oggetti pubblicati','legacy_fixable'=>'Vecchi ID protetti da Link Guard','legacy_remove'=>'Riferimenti Pubblicazioni da nascondere','missing'=>'Oggetti non pubblicati o ID irrisolti','unknown'=>'Collegamenti da verificare manualmente','external'=>'Collegamenti esterni non interrogati','anchor'=>'Ancore/separatori','duplicates'=>'Possibili duplicazioni','core_missing'=>'Pagine chiave non pubbliche','cpu_links'=>'Link CPU HTML presenti (su 2)','primary_assigned'=>'Menu principale assegnato (1/0)','demo_menu'=>'Demo nel menu (1/0)','truncated'=>'Limite scansione raggiunto (1/0)') as $key=>$label) : ?>
        <tr><th scope="row"><?php echo esc_html($label); ?></th><td><?php echo esc_html((string)$c[$key]); ?></td></tr>
      <?php endforeach; ?></tbody></table>
      <details style="margin-top:12px"><summary>Dettaglio voci del menu</summary><table class="widefat striped"><thead><tr><th>Voce</th><th>Esito locale</th></tr></thead><tbody><?php foreach ($scan['rows'] as $row) : ?><tr><td><?php echo esc_html($row['label']); ?></td><td><?php echo esc_html($row['detail']); ?></td></tr><?php endforeach; ?></tbody></table></details>
      <details style="margin-top:12px"><summary>Pagine chiave e collegamenti CPU</summary><ul><?php foreach ($scan['core'] as $slug=>$available) : ?><li><?php echo esc_html($slug.' — '.($available?'pubblicata':'da verificare')); ?></li><?php endforeach; foreach ($scan['cpu'] as $url=>$found) : ?><li><a href="<?php echo esc_url($url); ?>"><?php echo esc_html($url); ?></a> — <?php echo esc_html($found?'href rilevato nell’editor':'href non rilevato'); ?></li><?php endforeach; ?></ul></details>
      <details style="margin-top:12px"><summary>Tabella Link Guard (12 vecchi ID)</summary><table class="widefat striped"><thead><tr><th>Voce e ID</th><th>Destinazione</th><th>Stato</th></tr></thead><tbody><?php foreach (pensai_lg_legacy_map() as $id=>$row) : $target=pensai_lg_target($row[1]); ?><tr><td><?php echo esc_html($row[0].' · '.$id); ?></td><td><?php if ($target) : ?><a href="<?php echo esc_url($target['url']); ?>"><?php echo esc_html($row[1]); ?></a><?php else : ?>—<?php endif; ?></td><td><?php echo esc_html(pensai_lg_id_is_live($id)?'ID valido: conservato':($target?'Protezione disponibile':'Destinazione assente: nessun redirect')); ?></td></tr><?php endforeach; ?><tr><td>Pubblicazioni · 207</td><td>—</td><td><?php echo esc_html(pensai_lg_id_is_live(207)?'ID valido: conservato':'Voce nascosta; 404 conservato'); ?></td></tr></tbody></table></details>
      <h2>2. Esporta un caso RC4</h2>
      <p>Alternative suggerite in base alla diagnosi. Pesi iniziali: impatto 30%, convenienza 15%, rapidità 15%, sicurezza/reversibilità 20%, etica/trasparenza 20%. Soglia proposta 0,65. Tutti i giudizi, i gate, rischio e confidenza sono inizialmente ignoti: non si generano attestazioni.</p>
      <?php if (count($history)>=PENSAI_SG_MAX_CASES) : ?><p><strong>Registro pieno: esportalo e conservalo prima di svuotarlo.</strong></p><?php else : ?>
      <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>">
        <input type="hidden" name="action" value="pensai_sg_export"><?php wp_nonce_field('pensai_sg_export'); ?>
        <p><label>Scadenza <input type="date" name="deadline" required min="<?php echo esc_attr(wp_date('Y-m-d')); ?>" value="<?php echo esc_attr(wp_date('Y-m-d',time()+7*DAY_IN_SECONDS)); ?>"></label> <label>Priorità <select name="priority"><option value="LOW">Bassa</option><option value="MEDIUM" selected>Media</option><option value="HIGH">Alta</option><option value="CRITICAL">Critica</option></select></label></p>
        <p><label>Intervento aggiuntivo facoltativo <input type="text" name="custom_action" maxlength="160" class="regular-text" placeholder="Es. rivedere la pagina Metodo"></label></p>
        <p><label><input type="checkbox" name="confirm_export" value="1" required> Confermo l’esportazione della bozza tecnica, senza dati personali, credenziali o contenuti riservati.</label></p>
        <?php submit_button('Esporta bozza JSON RC4','primary','submit',false); ?>
      </form>
      <?php endif; ?>
      <p>Completa le valutazioni e le evidenze nel motore originale, senza cambiare titolo, obiettivo, scadenza, priorità, ID/nomi delle alternative o policy della bozza. In assenza di attestazioni sufficienti RC4 può astenersi.</p>
      <p><a href="https://github.com/mogol55/pensai-mcda/tree/b0a36cf064c6aa9053db14c8f15e8e5838156aaa/operational">Motore RC4 congelato su GitHub</a> · non usare la demo Hugging Face semplificata per questo scambio.</p>
      <h2>3. Importa Decision Record</h2>
      <p>Importazione riservata all’amministratore. Verifica di forma, correlazione al caso, versione RC4, Rust MATCHED e assenza di autorizzazione. L’impronta e l’audit dichiarato non sono una prova di autenticità: conserva il JSON originale e l’audit locale e verifica la provenienza.</p>
      <?php $pending=array_filter($history,function($entry){return empty($entry['decision']);}); if ($pending) : ?>
      <form method="post" enctype="multipart/form-data" action="<?php echo esc_url(admin_url('admin-post.php')); ?>">
        <input type="hidden" name="action" value="pensai_sg_import"><?php wp_nonce_field('pensai_sg_import'); ?>
        <p><label>Caso <select name="case_id" required><?php foreach ($pending as $id=>$entry) : ?><option value="<?php echo esc_attr($id); ?>"><?php echo esc_html($entry['state']['title']); ?></option><?php endforeach; ?></select></label></p>
        <p><label>File JSON RC4 (max 1 MB) <input name="record" type="file" accept=".json,application/json" required></label></p>
        <p><label><input type="checkbox" name="confirm_import" value="1" required> Confermo la provenienza dal motore originale e conservo il record e l’audit fuori da WordPress.</label></p>
        <?php submit_button('Importa e registra','primary','submit',false); ?>
      </form>
      <?php else : ?><p>Esporta prima un caso. <?php echo $history?'I casi già importati non vengono sovrascritti.':''; ?></p><?php endif; ?>
      <h2>4. Registro, revisione e post-check</h2>
      <p>Casi conservati: <?php echo esc_html((string)count($history)); ?> / <?php echo esc_html((string)PENSAI_SG_MAX_CASES); ?> — solo riepiloghi e impronte; non è il Decision Record completo né un audit crittografico RC4. Le approvazioni non avviano modifiche. Gli interventi vanno eseguiti separatamente e con backup.</p>
      <?php if (!$history) : ?><p>Nessun caso esportato.</p><?php endif; foreach ($history as $id=>$entry) : $decision=$entry['decision']??null; ?>
      <details style="padding:12px;margin:8px 0;background:#fff;border:1px solid #c3c4c7"><summary><strong><?php echo esc_html($entry['state']['title']); ?></strong> · <?php echo esc_html($decision?$decision['status']:'BOZZA ESPORTATA'); ?></summary>
      <p>Data: <?php echo esc_html($entry['created']); ?> · Priorità: <?php echo esc_html($entry['state']['priority']); ?> · Scadenza: <?php echo esc_html($entry['state']['deadline']); ?></p>
      <p>SHA-256 bozza: <code><?php echo esc_html($entry['draft_sha256']); ?></code></p>
      <?php if (!empty($entry['antiregression'])) : ?><p><strong>Caso antiregressione:</strong> <?php echo esc_html(pensai_sg_ar_context_text($entry['antiregression'])); ?> · Un rischio nullo o ignoto non consente di registrare approvazione.</p><?php endif; ?>
      <ul><?php foreach ($entry['names'] as $option_id=>$name) : ?><li><?php echo esc_html($option_id.' — '.$name); ?></li><?php endforeach; ?></ul>
      <?php if ($decision) : ?>
        <p><strong>Esito RC4 dichiarato:</strong> <?php echo esc_html($decision['status']); ?> · <?php echo esc_html($decision['winner']===null?'Nessuna alternativa':$entry['names'][$decision['winner']]); ?> · Score <?php echo esc_html(pensai_sg_number($decision['score'])); ?> · Confidenza <?php echo esc_html(pensai_sg_number($decision['confidence'])); ?> · Rischio <?php echo esc_html(pensai_sg_number($decision['risk_level'])); ?></p>
        <p>Request ID: <code><?php echo esc_html($decision['request_id']); ?></code> · Rust: MATCHED (dichiarato) · Esecuzione non autorizzata.</p>
        <p>SHA-256 file importato: <code><?php echo esc_html($decision['sha256']); ?></code><br>Audit dichiarato: sequenza <?php echo esc_html((string)$decision['audit_sequence']); ?> · <code><?php echo esc_html($decision['audit_head']); ?></code></p>
        <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>">
          <input type="hidden" name="action" value="pensai_sg_review"><input type="hidden" name="case_id" value="<?php echo esc_attr($id); ?>"><?php wp_nonce_field('pensai_sg_review'); ?>
          <label>Revisione <select name="review"><option value="SOSPESO">Sospendi</option><option value="RIFIUTATO">Rifiuta</option><?php if (pensai_sg_ar_can_approve($entry)) : ?><option value="APPROVATO_DA_UMANO">Approva per intervento separato</option><?php endif; ?></select></label>
          <label><input type="checkbox" name="confirm_review" value="1" required> Dichiaro la revisione umana; non autorizza azioni automatiche.</label> <?php submit_button('Registra revisione','secondary','submit',false); ?>
        </form>
        <?php if (!empty($entry['reviews'])) : $last_review=end($entry['reviews']); ?><p>Ultima revisione: <?php echo esc_html($last_review['status'].' · '.$last_review['at']); ?></p>
        <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>">
          <input type="hidden" name="action" value="pensai_sg_postcheck"><input type="hidden" name="case_id" value="<?php echo esc_attr($id); ?>"><?php wp_nonce_field('pensai_sg_postcheck'); ?>
          <label>Esito dichiarato <select name="postcheck"><option value="DA_VERIFICARE">Da verificare</option><option value="RISOLTO_DICHIARATO">Risolto</option><option value="NON_RISOLTO_DICHIARATO">Non risolto</option></select></label> <label><input type="checkbox" name="confirm_postcheck" value="1" required> Registra una nuova diagnosi locale; il collaudo HTTP resta manuale.</label> <?php submit_button('Registra post-check','secondary','submit',false); ?>
        </form>
        <?php endif; endif; ?>
      <?php if (!empty($entry['postchecks'])) : $last=end($entry['postchecks']); ?><p>Ultimo post-check: <?php echo esc_html($last['status'].' · '.$last['at']); ?></p><?php if (!empty($last['antiregression'])) : ?><p>Impronta post-check locale: <code><?php echo esc_html($last['antiregression']['current_sha256']); ?></code> · requisiti locali: <?php echo esc_html($last['antiregression']['checks_ok']?'presenti':'da verificare'); ?></p><?php elseif (!empty($entry['antiregression'])) : ?><p>Post-check senza impronta antiregressione valida: non consente la promozione.</p><?php endif; ?><table class="widefat striped"><thead><tr><th>Indicatore locale</th><th>Prima</th><th>Dopo</th></tr></thead><tbody><?php foreach (array('legacy_fixable','legacy_remove','missing','unknown','duplicates','core_missing','cpu_links','demo_menu') as $key) : ?><tr><td><?php echo esc_html($key); ?></td><td><?php echo esc_html((string)($entry['before'][$key]??0)); ?></td><td><?php echo esc_html((string)($last['counts'][$key]??0)); ?></td></tr><?php endforeach; ?></tbody></table><?php endif; ?>
      </details><?php endforeach; ?>
      <h2>5. Ripristino e conservazione</h2>
      <p>Disattivando Site Guardian si disattiva Link Guard. Nessun contenuto o permalink è riscritto. Per annullare eventuali interventi manuali utilizzare revisioni o backup WordPress. Limite di 20 casi e 20 revisioni/post-check per caso: nessuna eliminazione automatica. Archivia il registro prima di svuotarlo; conserva i documenti originali in locale.</p>
      <?php if ($history) : ?>
      <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>"><input type="hidden" name="action" value="pensai_sg_export_history"><?php wp_nonce_field('pensai_sg_export_history'); ?><?php submit_button('Esporta registro JSON','secondary','submit',false); ?></form>
      <details><summary>Elimina il solo registro memorizzato dal plugin</summary><form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>"><input type="hidden" name="action" value="pensai_sg_clear"><?php wp_nonce_field('pensai_sg_clear'); ?><p><label><input type="checkbox" name="confirm_clear" value="1" required> Ho archiviato il registro e confermo la cancellazione definitiva dei soli riepiloghi locali (non dei file RC4 o delle pagine).</label></p><?php submit_button('Svuota registro','delete','submit',false); ?></form></details><?php endif; ?>
    </div>
    <?php
}
