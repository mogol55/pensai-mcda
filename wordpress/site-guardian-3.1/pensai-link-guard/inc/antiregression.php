<?php
/** Stato di riferimento locale. Nessun calcolo MCDA, HTTP, ripristino o modifica di contenuti. */
if (!defined('ABSPATH')) { exit; }

const PENSAI_AR_STORE = 'pensai_sg_antiregression_v3';
const PENSAI_AR_LOCK = 'pensai_sg_antiregression_lock_v3';
const PENSAI_AR_SCHEMA = 'pensai-site-baseline-1';
const PENSAI_AR_MAX_BASELINES = 8;
const PENSAI_AR_MAX_STATE_BYTES = 500000;

function pensai_sg_ar_json($value) {
    return wp_json_encode($value, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
}
function pensai_sg_ar_hash($value) {
    $raw=pensai_sg_ar_json($value);
    return is_string($raw)?hash('sha256',$raw):null;
}
function pensai_sg_ar_map($map) { ksort($map,SORT_STRING); return $map; }
function pensai_sg_ar_problem(&$problems,$message) { if (!in_array($message,$problems,true)) { $problems[]=$message; } }

/** URL pubblico interno esatto: niente query, credenziali, porte, frammenti o host terzi. */
function pensai_sg_ar_path($url) {
    if (!is_string($url) || $url==='' || strlen($url)>2048 || preg_match('/[\x00-\x20\\\\]/',$url)) { return null; }
    $p=wp_parse_url($url);
    if (!is_array($p) || isset($p['query']) || isset($p['fragment']) || isset($p['user']) || isset($p['pass']) || isset($p['port'])) { return null; }
    if (isset($p['host'])) {
        if (!pensai_lg_same_host($p['host']) || (isset($p['scheme'])&&!in_array(strtolower($p['scheme']),array('http','https'),true))) { return null; }
    } elseif (isset($p['scheme']) || substr($url,0,1)!=='/') { return null; }
    $path=$p['path']??'/';
    if (!is_string($path)||substr($path,0,1)!=='/'||strpos($path,'//')!==false||preg_match('~(?:^|/)\.\.?(/|$)~',$path)) { return null; }
    return '/'.trim($path,'/');
}
function pensai_sg_ar_href_is($href,$expected) {
    if (!is_string($href)) { return false; }
    if ($href===$expected) { return true; }
    $a=pensai_sg_ar_path($href); $b=pensai_sg_ar_path($expected);
    return $a!==null && $b!==null && $a===$b;
}

/** Codice attivo del tema: impronte di file web/testuali entro limiti; nessun contenuto conservato. */
function pensai_sg_ar_theme_files($root,&$problems) {
    $files=array(); $bytes=0; $visited=0;
    if (!is_string($root)||!is_dir($root)||is_link($root)) { pensai_sg_ar_problem($problems,'Cartella tema non verificabile.'); return $files; }
    $base=realpath($root); if ($base===false) { pensai_sg_ar_problem($problems,'Cartella tema non risolvibile.'); return $files; }
    try {
        $it=new RecursiveIteratorIterator(new RecursiveDirectoryIterator($base,FilesystemIterator::SKIP_DOTS));
        foreach ($it as $file) {
            if (++$visited>2000) { pensai_sg_ar_problem($problems,'Limite inventario tema raggiunto.'); break; }
            if ($file->isLink()) { pensai_sg_ar_problem($problems,'Link simbolico nel tema non seguito.'); continue; }
            if (!$file->isFile()||!in_array(strtolower($file->getExtension()),array('php','css','js','json','html','htm'),true)) { continue; }
            $path=$file->getRealPath(); $size=$file->getSize();
            if (!is_string($path)||strpos($path,$base.DIRECTORY_SEPARATOR)!==0||$size<0||$size>4000000||count($files)>=500||$bytes+$size>20000000) { pensai_sg_ar_problem($problems,'Limite dati tema raggiunto o file non verificabile.'); break; }
            $bytes+=$size; $sha=is_readable($path)?hash_file('sha256',$path):false;
            if (!is_string($sha)) { pensai_sg_ar_problem($problems,'Impossibile leggere un file del tema.'); continue; }
            $relative=str_replace(DIRECTORY_SEPARATOR,'/',substr($path,strlen($base)+1));
            $files[$relative]=$sha;
        }
    } catch (Throwable $e) { pensai_sg_ar_problem($problems,'Inventario file del tema incompleto.'); }
    return pensai_sg_ar_map($files);
}

/** Acquisizione finita e senza HTTP. Include solo pagine/articoli pubblici non protetti. */
function pensai_sg_ar_snapshot() {
    try { return pensai_sg_ar_collect(); }
    catch (Throwable $e) { return array('complete'=>false,'problems'=>array('Inventario interrotto per errore locale: nessuna promozione.'),'checks'=>array(),'state'=>null,'sha256'=>null); }
}
function pensai_sg_ar_collect() {
    $problems=array(); $checks=array(); $documents=array(); $menus=array(); $plugins=array(); $settings=array(); $themes=array(); $theme_code=array();
    if (!pensai_lg_is_pensai()) { return array('complete'=>false,'problems'=>array('Dominio non autorizzato.'),'checks'=>array(),'state'=>null,'sha256'=>null); }
    $routes=array('demo','metodo','risolvo-2','progetti-2','progetti','servizi-esterni-e-dati','contatti','pensai-browser');
    $targets=array();
    foreach ($routes as $slug) {
        $target=pensai_lg_target($slug); $checks['pagina:'.$slug]=(bool)$target;
        if ($target) { $targets[$slug]=$target; }
    }
    $expected=array(
        'progetti-2'=>array('browser_in_progetti'=>home_url('/pensai-browser/')),
        'pensai-browser'=>array(
            'browser_codice'=>'https://github.com/mogol55/pensai-mcda/tree/8685ae4eba524029ff192fad59bf7c48fb7909c6/browser_active',
            'browser_audit'=>'https://github.com/mogol55/pensai-mcda/pull/18',
            'browser_gate'=>'https://github.com/mogol55/pensai-mcda/issues/16',
            'browser_demo'=>home_url('/demo/')),
        'demo'=>array('cpu_documentazione'=>pensai_sg_cpu_urls()[0], 'cpu_configurazione'=>pensai_sg_cpu_urls()[1])
    );
    foreach ($expected as $group) { foreach ($group as $key=>$url) { $checks[$key]=false; } }
    $checks['browser_menu']=false;
    $checks['browser_senza_autocollegamento']=false;
    $checks['menu_senza_oggetti_mancanti']=true;
    $checks['contenuto_senza_link_locali_mancanti']=true;
    $ids=get_posts(array('post_type'=>array('page','post'),'post_status'=>'publish','has_password'=>false,'posts_per_page'=>301,'fields'=>'ids','orderby'=>'ID','order'=>'ASC','suppress_filters'=>true,'no_found_rows'=>true,'ignore_sticky_posts'=>true,'update_post_meta_cache'=>false,'update_post_term_cache'=>false));
    if (!is_array($ids)) { $ids=array(); pensai_sg_ar_problem($problems,'Inventario contenuti non disponibile.'); }
    if (count($ids)>300) { pensai_sg_ar_problem($problems,'Oltre 300 pagine/articoli pubblici: inventario incompleto.'); $ids=array_slice($ids,0,300); }
    if (!class_exists('WP_HTML_Tag_Processor')) { pensai_sg_ar_problem($problems,'Parser HTML WordPress non disponibile.'); }
    $total_bytes=0; $total_links=0;
    // Solo i link a post/pagine risolvibili e i vecchi ID sono diagnosticati a livello DB; non è un test 404.
    $link_cache=array();
    foreach ($ids as $id) {
        $post=get_post((int)$id);
        if (!($post instanceof WP_Post)||!in_array($post->post_type,array('page','post'),true)||$post->post_status!=='publish'||(string)$post->post_password!=='') { pensai_sg_ar_problem($problems,'Contenuti cambiati durante la scansione.'); continue; }
        $raw=(string)$post->post_content; $n=strlen($raw);
        if ($n>500000||$total_bytes+$n>8000000) { pensai_sg_ar_problem($problems,'Limite contenuti raggiunto; confronto incompleto.'); break; }
        $total_bytes+=$n;
        $url=get_permalink($post); $path=pensai_sg_ar_path($url);
        $links=array(); $local=array('missing'=>0,'unknown'=>0,'legacy_fixable'=>0,'legacy_remove'=>0);
        // Le pagine richieste sono individuate per ID, non per il solo titolo.
        $is_browser=isset($targets['pensai-browser'])&&(int)$targets['pensai-browser']['id']===(int)$post->ID;
        if ($is_browser && class_exists('WP_HTML_Tag_Processor')) { $checks['browser_senza_autocollegamento']=true; }
        $required=array(); foreach ($expected as $slug=>$links_expected) { if (isset($targets[$slug]) && (int)$targets[$slug]['id']===(int)$post->ID) { $required=$links_expected; break; } }
        if (class_exists('WP_HTML_Tag_Processor')) {
            $parser=new WP_HTML_Tag_Processor($raw);
            while ($parser->next_tag('A')) {
                $href=$parser->get_attribute('href'); if (!is_string($href)||$href==='') { continue; }
                if (++$total_links>3000||strlen($href)>8192) { pensai_sg_ar_problem($problems,'Limite collegamenti raggiunto; confronto incompleto.'); break; }
                $link_hash=hash('sha256',$href); $links[]=$link_hash;
                if ($is_browser&&pensai_sg_ar_href_is($href,home_url('/pensai-browser/'))) { $checks['browser_senza_autocollegamento']=false; }
                foreach ($required as $key=>$url_expected) { if (pensai_sg_ar_href_is($href,$url_expected)) { $checks[$key]=true; } }
                // Non simulare la risoluzione di link relativi al documento. Non inviare richieste di rete.
                if (pensai_sg_ar_path($href)!==null||pensai_lg_legacy_id($href)>0) {
                    if (!isset($link_cache[$link_hash])) {
                        if (count($link_cache)>=400) { pensai_sg_ar_problem($problems,'Limite 400 link interni distinti da risolvere raggiunto.'); break; }
                        $r=pensai_sg_check_item((object)array('url'=>$href,'type'=>'custom')); $link_cache[$link_hash]=$r['kind'];
                    }
                    $kind=$link_cache[$link_hash]; if (isset($local[$kind])) { $local[$kind]++; }
                }
            }
        }
        // Solo impronte, identificativi pubblici e contatori: niente testo, password o URL con query.
        if ($local['missing']>0) { $checks['contenuto_senza_link_locali_mancanti']=false; }
        $documents[(string)$post->ID]=array('type'=>(string)$post->post_type,'slug'=>(string)$post->post_name,'parent'=>(int)$post->post_parent,'order'=>(int)$post->menu_order,'path'=>$path,'permalink_sha256'=>hash('sha256',(string)$url),'title_sha256'=>hash('sha256',(string)$post->post_title),'content_sha256'=>hash('sha256',$raw),'excerpt_sha256'=>hash('sha256',(string)$post->post_excerpt),'template_sha256'=>hash('sha256',(string)get_page_template_slug($post->ID)),'links_sha256'=>pensai_sg_ar_hash($links),'links_count'=>count($links),'local_links'=>$local);
        if ($total_links>3000) { break; }
    }
    foreach ($targets as $target) { if (!isset($documents[(string)$target['id']])) { pensai_sg_ar_problem($problems,'Una pagina chiave non è stata inventariata.'); } }
    $locations=get_nav_menu_locations(); if (!is_array($locations)) { $locations=array(); pensai_sg_ar_problem($problems,'Posizioni menu non disponibili.'); }
    $locations=pensai_sg_ar_map(array_map('intval',$locations));
    $mid=(int)($locations['primary']??0); $checks['menu_principale']=$mid>0;
    if ($mid) {
        $items=wp_get_nav_menu_items($mid);
        if (!is_array($items)) { pensai_sg_ar_problem($problems,'Menu principale non leggibile.'); $items=array(); }
        if (count($items)>500) { pensai_sg_ar_problem($problems,'Menu principale oltre 500 voci.'); $items=array_slice($items,0,500); }
        // Ricalcolo della sola trasformazione Link Guard già esistente, non una nuova logica di reindirizzamento.
        $effective=array(); foreach (pensai_lg_repair_menu($items,(object)array()) as $item) { if (is_object($item)&&isset($item->ID)) { $effective[(string)$item->ID]=$item; } }
        $sequence=0;
        foreach ($items as $item) {
            if (!is_object($item)||!isset($item->ID)) { pensai_sg_ar_problem($problems,'Voce menu non interpretabile.'); continue; }
            $key=(string)$item->ID; $actual=$effective[$key]??null; $r=pensai_sg_check_item($item);
            if ($actual&&$r['kind']==='missing') { $checks['menu_senza_oggetti_mancanti']=false; }
            $actual_url=$actual?(string)($actual->url??''):'';
            if ($actual&&pensai_sg_ar_href_is($actual_url,home_url('/pensai-browser/'))) { $checks['browser_menu']=true; }
            $menus[$key]=array('position'=>++$sequence,'parent'=>(int)($item->menu_item_parent??0),'object_id'=>(int)($item->object_id??0),'type'=>(string)($item->type??''),'title_sha256'=>hash('sha256',(string)($item->title??'')),'url_sha256'=>hash('sha256',(string)($item->url??'')),'effective_retained'=>$actual!==null,'effective_parent'=>$actual?(int)($actual->menu_item_parent??0):null,'effective_path'=>pensai_sg_ar_path($actual_url),'effective_url_sha256'=>$actual?hash('sha256',$actual_url):null,'diagnosis'=>$r['kind']);
        }
    }
    $active=array_map('strval',(array)get_option('active_plugins',array())); sort($active,SORT_STRING);
    $network=is_multisite()?array_keys((array)get_site_option('active_sitewide_plugins',array())):array(); sort($network,SORT_STRING);
    if (!function_exists('get_plugins')) { require_once ABSPATH.'wp-admin/includes/plugin.php'; }
    $installed=get_plugins(); $mu=function_exists('get_mu_plugins')?get_mu_plugins():array(); $dropins=function_exists('get_dropins')?get_dropins():array();
    if (!is_array($installed)||!is_array($mu)||!is_array($dropins)||count($installed)+count($mu)+count($dropins)>300) { pensai_sg_ar_problem($problems,'Inventario plugin non disponibile o oltre 300 componenti.'); }
    else {
        foreach ($installed as $key=>$data) { $plugins['plugin:'.$key]=array('version'=>(string)($data['Version']??''),'active'=>in_array($key,$active,true),'network_active'=>in_array($key,$network,true)); }
        foreach ($mu as $key=>$data) { $plugins['mu:'.$key]=array('version'=>(string)($data['Version']??''),'active'=>true); }
        foreach ($dropins as $key=>$data) { $plugins['dropin:'.$key]=array('version'=>(string)($data['Version']??''),'present'=>true); }
        foreach (array_merge($active,$network) as $key) { if (!isset($installed[$key])) { pensai_sg_ar_problem($problems,'Un plugin attivo non è presente nell’inventario.'); } }
    }
    $all_themes=wp_get_themes();
    if (!is_array($all_themes)||count($all_themes)>100) { pensai_sg_ar_problem($problems,'Inventario temi non disponibile o oltre 100 temi.'); }
    else { foreach ($all_themes as $key=>$theme) { $themes[(string)$key]=array('version'=>(string)$theme->get('Version')); } }
    $theme=wp_get_theme();
    if (!$theme->exists()) { pensai_sg_ar_problem($problems,'Tema attivo non disponibile.'); }
    else {
        $theme_code['active']=pensai_sg_ar_theme_files($theme->get_stylesheet_directory(),$problems);
        if ($theme->get_template()!==$theme->get_stylesheet()) { $theme_code['parent']=pensai_sg_ar_theme_files($theme->get_template_directory(),$problems); }
    }
    // Impronte dei file interni Guardian; non vengono esportati i loro contenuti.
    $guardian_files=array();
    foreach (array('pensai-link-guard.php','inc/site-guardian.php','inc/antiregression.php','inc/rc4-draft.json','inc/ecosystem-registry.php','inc/ecosystem-registry.json') as $file) {
        $full=dirname(__DIR__).'/'.$file; $sha=is_readable($full)?hash_file('sha256',$full):false;
        if (!is_string($sha)) { pensai_sg_ar_problem($problems,'File Guardian non verificabile.'); } else { $guardian_files[$file]=$sha; }
    }
    if (!pensai_er_load()) { pensai_sg_ar_problem($problems,'Ecosystem Registry non verificabile: confronto incompleto.'); }
    $settings=array('guardian_files'=>pensai_sg_ar_map($guardian_files),'wordpress'=>(string)get_bloginfo('version'),'php'=>PHP_VERSION,'home'=>home_url('/'),'stylesheet'=>(string)get_stylesheet(),'template'=>(string)get_template(),'show_on_front'=>(string)get_option('show_on_front'),'page_on_front'=>(int)get_option('page_on_front'),'page_for_posts'=>(int)get_option('page_for_posts'),'blog_public'=>(int)get_option('blog_public'),'permalink_sha256'=>hash('sha256',(string)get_option('permalink_structure')),'menu_locations'=>$locations,'guardian_version'=>PENSAI_SG_VERSION);
    $state=array('schema'=>PENSAI_AR_SCHEMA,'settings'=>pensai_sg_ar_map($settings),'documents'=>pensai_sg_ar_map($documents),'menu'=>pensai_sg_ar_map($menus),'plugins'=>pensai_sg_ar_map($plugins),'themes'=>pensai_sg_ar_map($themes),'theme_code'=>pensai_sg_ar_map($theme_code),'checks'=>pensai_sg_ar_map($checks));
    $json=pensai_sg_ar_json($state);
    if (!is_string($json)||strlen($json)>PENSAI_AR_MAX_STATE_BYTES) { pensai_sg_ar_problem($problems,'Stato oltre il limite di conservazione o non codificabile.'); }
    return array('complete'=>!$problems,'problems'=>$problems,'checks'=>$state['checks'],'state'=>$state,'sha256'=>is_string($json)?hash('sha256',$json):null);
}

/** Il registro non è una firma e non è un backup: nessuna scrittura fuori dalla sua opzione. */
function pensai_sg_ar_registry() {
    $r=get_option(PENSAI_AR_STORE,null);
    if ($r===null) { return array('active'=>null,'baselines'=>array()); }
    if (!is_array($r)||!array_key_exists('active',$r)||!is_array($r['baselines']??null)||count($r['baselines'])>PENSAI_AR_MAX_BASELINES||($r['active']!==null&&(!is_string($r['active'])||!isset($r['baselines'][$r['active']])))||($r['active']===null&&!empty($r['baselines']))) { return new WP_Error('ar_store','Registro antiregressione non valido; non verrà sovrascritto.'); }
    foreach ($r['baselines'] as $id=>$baseline) {
        if (!pensai_sg_uuid($id)||!is_array($baseline)||($baseline['id']??null)!==$id||!is_array($baseline['state']??null)||($baseline['state']['schema']??null)!==PENSAI_AR_SCHEMA||!is_string($baseline['created_at']??null)||!pensai_sg_sha($baseline['sha256']??null)||!hash_equals($baseline['sha256'],(string)pensai_sg_ar_hash($baseline['state']))) { return new WP_Error('ar_integrity','Impronta di riferimento non valida; confronto e promozione sospesi.'); }
        foreach (array('settings','documents','menu','plugins','themes','theme_code','checks') as $g) { if (!is_array($baseline['state'][$g]??null)) { return new WP_Error('ar_integrity','Formato del riferimento non valido.'); } }
    }
    return $r;
}
function pensai_sg_ar_active($r) { return !is_wp_error($r)&&$r['active']!==null?$r['baselines'][$r['active']]:null; }
function pensai_sg_ar_good_checks($snapshot) { return !empty($snapshot['complete'])&&!empty($snapshot['checks'])&&!in_array(false,$snapshot['checks'],true); }

/** Delta deterministico, senza valori di rischio, punteggi o inferenze di regressione. */
function pensai_sg_ar_delta($before,$after) {
    $groups=array('settings','documents','menu','plugins','themes','theme_code','checks');
    $delta=array(); $counts=array(); $total=0;
    foreach ($groups as $g) {
        $previous=$before[$g]??array(); $current=$after[$g]??array();
        $keys=array_unique(array_merge(array_keys($previous),array_keys($current))); sort($keys,SORT_STRING);
        $counts[$g]=array('added'=>0,'removed'=>0,'changed'=>0);
        foreach ($keys as $key) {
            $old=array_key_exists($key,$previous); $new=array_key_exists($key,$current); $fields=array();
            if (!$old) { $kind='added'; } elseif (!$new) { $kind='removed'; } elseif ($previous[$key]!==$current[$key]) {
                $kind='changed';
                if (is_array($previous[$key])&&is_array($current[$key])) {
                    foreach (array_unique(array_merge(array_keys($previous[$key]),array_keys($current[$key]))) as $field) { if (!array_key_exists($field,$previous[$key])||!array_key_exists($field,$current[$key])||$previous[$key][$field]!==$current[$key][$field]) { $fields[]=(string)$field; } }
                    sort($fields,SORT_STRING);
                }
            } else { continue; }
            $counts[$g][$kind]++; $total++;
            $delta[]=array('group'=>$g,'key'=>(string)$key,'kind'=>$kind,'fields'=>$fields);
        }
    }
    return array('total'=>$total,'counts'=>$counts,'changes'=>$delta);
}
function pensai_sg_ar_report($snapshot,$baseline) {
    $failed=array_keys(array_filter($snapshot['checks'],function($v){return $v===false;}));
    $delta=$baseline&&is_array($snapshot['state'])?pensai_sg_ar_delta($baseline['state'],$snapshot['state']):null;
    if (!$snapshot['complete']) { $status='INCOMPLETO'; }
    elseif ($failed) { $status='REQUISITI_DA_VERIFICARE'; }
    elseif (!$baseline) { $status='NESSUN_RIFERIMENTO'; }
    elseif ($delta['total']||$baseline['sha256']!==$snapshot['sha256']) { $status='VARIAZIONI_DA_RIESAMINARE'; }
    else { $status='COINCIDE_LOCALMENTE'; }
    return array('status'=>$status,'baseline_id'=>$baseline?$baseline['id']:null,'baseline_sha256'=>$baseline?$baseline['sha256']:null,'current_sha256'=>$snapshot['sha256'],'complete'=>$snapshot['complete'],'failed_checks'=>$failed,'problems'=>$snapshot['problems'],'delta'=>$delta,'scope'=>'WORDPRESS_LOCAL_NO_HTTP_NO_RESTORE','risk_level'=>null,'execution_authorized'=>false);
}
function pensai_sg_ar_context_text($context) {
    return sprintf('Riferimento %s; impronta precedente %s; impronta osservata %s; variazioni %d; controlli locali mancanti %d. Non è verifica HTTP o misura del rischio.',(string)($context['baseline_id']??''),substr((string)($context['baseline_sha256']??''),0,16),substr((string)($context['observed_sha256']??''),0,16),(int)($context['changes']??0),(int)($context['failed_checks']??0));
}
function pensai_sg_ar_export_context() {
    $r=pensai_sg_ar_registry(); if (is_wp_error($r)) { return $r; }
    $b=pensai_sg_ar_active($r); $s=pensai_sg_ar_snapshot();
    if (!$b||!$s['complete']||$b['id']!==pensai_sg_post_text('ar_baseline')||$s['sha256']!==pensai_sg_post_text('ar_expected')) { return new WP_Error('ar_stale','Riferimento o inventario cambiato/incompleto. Aggiorna la schermata.'); }
    $report=pensai_sg_ar_report($s,$b);
    if ('COINCIDE_LOCALMENTE'===$report['status']) { return new WP_Error('ar_no_delta','Nessuna variazione locale; usa il normale caso RC4 per nuove proposte.'); }
    return array('baseline_id'=>$b['id'],'baseline_sha256'=>$b['sha256'],'observed_sha256'=>$s['sha256'],'changes'=>(int)$report['delta']['total'],'failed_checks'=>count($report['failed_checks']),'scope'=>'LOCAL_DECLARED_ONLY');
}
function pensai_sg_ar_can_approve($entry) {
    $d=$entry['decision']??null;
    if (!$d||!in_array($d['status']??'',array('RACCOMANDAZIONE','APPROVAZIONE_UMANA_RICHIESTA'),true)) { return false; }
    if (empty($entry['antiregression'])) { return true; } // compatibilità del registro 2.0
    $risk=$d['risk_level']??null;
    return pensai_sg_unit($risk)&&$risk>0&&($d['execution_authorized']??null)===false&&($d['rust']??'')==='MATCHED'; // solo vincolo di accettazione: non calcola rischio né punteggio
}
function pensai_sg_ar_postcheck_context($entry) {
    $r=pensai_sg_ar_registry(); if (is_wp_error($r)) { return null; }
    $b=pensai_sg_ar_active($r); $s=pensai_sg_ar_snapshot();
    if (!$b||($entry['antiregression']['baseline_id']??null)!==$b['id']||!$s['complete']) { return null; }
    return array('baseline_id'=>$b['id'],'current_sha256'=>$s['sha256'],'checks_ok'=>pensai_sg_ar_good_checks($s));
}
/** Per promuovere un nuovo stato, un caso originale RC4, revisione e post-check devono riferirsi al riferimento e all'impronta attuale. */
function pensai_sg_ar_promotion_case($history,$baseline,$snapshot) {
    if (!$baseline||!pensai_sg_ar_good_checks($snapshot)) { return null; }
    foreach ($history as $id=>$entry) {
        $context=$entry['antiregression']??null; $reviews=$entry['reviews']??array(); $posts=$entry['postchecks']??array();
        if (!is_array($context)||($context['baseline_id']??null)!==$baseline['id']||($context['baseline_sha256']??null)!==$baseline['sha256']||!pensai_sg_ar_can_approve($entry)||!$reviews||!$posts) { continue; }
        $review=end($reviews); $post=end($posts); $p=$post['antiregression']??null;
        if (($review['status']??'')==='APPROVATO_DA_UMANO'&&($post['status']??'')==='RISOLTO_DICHIARATO'&&($post['review_count']??null)===count($reviews)&&($p['baseline_id']??null)===$baseline['id']&&($p['current_sha256']??null)===$snapshot['sha256']&&($p['checks_ok']??null)===true) { return (string)$id; }
    }
    return null;
}
function pensai_sg_ar_lock() { return add_option(PENSAI_AR_LOCK,time(),'',false); }
function pensai_sg_ar_save($r) { return update_option(PENSAI_AR_STORE,$r,false)||get_option(PENSAI_AR_STORE,null)===$r; }
function pensai_sg_ar_back($notice) { wp_safe_redirect(add_query_arg(array('page'=>'pensai-link-guard','ar_notice'=>$notice),admin_url('tools.php'))); exit; }

function pensai_sg_ar_freeze() {
    pensai_sg_check_admin('pensai_sg_ar_freeze');
    foreach (array('ar_backup','ar_public','ar_risk') as $key) { if ('1'!==pensai_sg_post_text($key)) { wp_die('Conferme umane di backup, collaudo pubblico e rischio residuo mancanti.'); } }
    $s=pensai_sg_ar_snapshot();
    if (!pensai_sg_ar_good_checks($s)||$s['sha256']!==pensai_sg_post_text('ar_expected')) { wp_die('Inventario cambiato, incompleto o requisiti locali mancanti. Aggiorna e verifica.'); }
    if (!pensai_sg_ar_lock()) { wp_die('Registro antiregressione occupato. Non sovrascrivere il riferimento.'); }
    $notice='freeze_error';
    try {
        $r=pensai_sg_ar_registry();
        if (!is_wp_error($r)&&count($r['baselines'])<PENSAI_AR_MAX_BASELINES) {
            $b=pensai_sg_ar_active($r); $expected=pensai_sg_post_text('ar_baseline');
            if (($b?$b['id']:'')===$expected) {
                if ($b&&$b['sha256']===$s['sha256']) { $notice='unchanged'; }
                else {
                    $case=$b?pensai_sg_ar_promotion_case(pensai_sg_history(),$b,$s):null;
                    if (!$b||$case) {
                        $id=wp_generate_uuid4();
                        $r['baselines'][$id]=array('id'=>$id,'created_at'=>gmdate('c'),'sha256'=>$s['sha256'],'state'=>$s['state'],'previous_id'=>$b?$b['id']:null,'rc4_case_id'=>$case,'backup_and_public_test_declared'=>true,'residual_risk_review_declared'=>true,'execution_authorized'=>false);
                        $r['active']=$id; if (pensai_sg_ar_save($r)) { $notice='frozen'; }
                    } else { $notice='promotion_required'; }
                }
            }
        }
    } finally { delete_option(PENSAI_AR_LOCK); }
    pensai_sg_ar_back($notice);
}
add_action('admin_post_pensai_sg_ar_freeze','pensai_sg_ar_freeze');

function pensai_sg_ar_export() {
    pensai_sg_check_admin('pensai_sg_ar_export');
    $r=pensai_sg_ar_registry(); if (is_wp_error($r)) { wp_die(esc_html($r->get_error_message())); }
    $s=pensai_sg_ar_snapshot(); $b=pensai_sg_ar_active($r);
    // Lo stato incompleto resta esportabile ma chiaramente etichettato, non promuovibile.
    $payload=array('schema'=>PENSAI_AR_SCHEMA,'version'=>PENSAI_SG_VERSION,'exported_at'=>gmdate('c'),'scope'=>'LOCAL_METADATA_AND_HASHES_ONLY_NOT_A_BACKUP','report'=>pensai_sg_ar_report($s,$b),'current_state'=>$s['state'],'registry'=>$r);
    $raw=wp_json_encode($payload,JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES);
    if (!is_string($raw)) { wp_die('Esportazione non riuscita.'); }
    nocache_headers(); header('Content-Type: application/json; charset=utf-8'); header('Content-Disposition: attachment; filename="PENSAI-Site-Freeze-'.gmdate('Ymd-His').'.json"'); header('X-Content-Type-Options: nosniff'); echo $raw; exit;
}
add_action('admin_post_pensai_sg_ar_export','pensai_sg_ar_export');

/** Solo una baseline storica, mai quella attiva; richiede esportazione dichiarata. */
function pensai_sg_ar_archive() {
    pensai_sg_check_admin('pensai_sg_ar_archive');
    $id=pensai_sg_post_text('ar_archive_id');
    if (!pensai_sg_uuid($id)||'1'!==pensai_sg_post_text('ar_archive_confirm')||!pensai_sg_ar_lock()) { wp_die('Conferma non valida o registro occupato.'); }
    $message='archive_error';
    try { $r=pensai_sg_ar_registry(); if (!is_wp_error($r)&&$r['active']!==$id&&isset($r['baselines'][$id])) { unset($r['baselines'][$id]); if (pensai_sg_ar_save($r)) { $message='archived'; } } }
    finally { delete_option(PENSAI_AR_LOCK); }
    pensai_sg_ar_back($message);
}
add_action('admin_post_pensai_sg_ar_archive','pensai_sg_ar_archive');

function pensai_sg_ar_screen($history) {
    $r=pensai_sg_ar_registry();
    echo '<hr><h2 id="pensai-antiregression">0. Antiregressione — PENSAI Site Freeze</h2><p>Il rischio residuo tende a zero senza essere mai presunto nullo. Confronto locale su richiesta: non è un backup, una certificazione, un test HTTP/404 o un giudizio MCDA. Nessun ripristino automatico.</p>';
    $notices=array('frozen'=>'Nuovo riferimento registrato; conserva l’esportazione privata e il backup completo.','unchanged'=>'Il riferimento coincide: nessuna nuova registrazione.','freeze_error'=>'Stato non registrato: controlla registro, capienza e riferimento.','promotion_required'=>'Occorrono caso RC4 antiregressione, rischio residuo positivo, revisione e post-check dell’impronta attuale.','archived'=>'Riferimento storico rimosso dal registro locale; quello attivo è conservato.','archive_error'=>'Riferimento storico non rimosso.');
    $notice=isset($_GET['ar_notice'])&&is_string($_GET['ar_notice'])?sanitize_key(wp_unslash($_GET['ar_notice'])):'';
    if (isset($notices[$notice])) { echo '<div class="notice notice-info"><p>'.esc_html($notices[$notice]).'</p></div>'; }
    if (is_wp_error($r)) { echo '<div class="notice notice-error"><p>'.esc_html($r->get_error_message()).'</p></div>'; return; }
    $s=pensai_sg_ar_snapshot(); $b=pensai_sg_ar_active($r); $report=pensai_sg_ar_report($s,$b);
    $can_freeze=pensai_sg_ar_good_checks($s)&&count($r['baselines'])<PENSAI_AR_MAX_BASELINES&&(!$b||($b['sha256']!==$s['sha256']&&pensai_sg_ar_promotion_case($history,$b,$s)));
    $labels=array('INCOMPLETO'=>'Inventario incompleto — nessuna promozione','REQUISITI_DA_VERIFICARE'=>'Requisiti mancanti — da verificare','NESSUN_RIFERIMENTO'=>'Nessuno stato di riferimento','VARIAZIONI_DA_RIESAMINARE'=>'Variazioni — da riesaminare','COINCIDE_LOCALMENTE'=>'Coincide localmente con il riferimento');
    ?>
    <div style="padding:16px;border:1px solid #c3c4c7;background:#fff;max-width:1100px">
    <h3><?php echo esc_html($labels[$report['status']]); ?></h3>
    <p>Riferimenti conservati: <?php echo esc_html((string)count($r['baselines'])); ?> / <?php echo esc_html((string)PENSAI_AR_MAX_BASELINES); ?>. <?php if ($b) { echo esc_html('Attivo: '.$b['created_at'].' · '.$b['id']); } ?></p>
    <?php if ($b) : ?><p>SHA-256 riferimento: <code><?php echo esc_html($b['sha256']); ?></code></p><?php endif; ?>
    <p>SHA-256 attuale: <code><?php echo esc_html($s['sha256']??'non disponibile'); ?></code></p>
    <p>Inventario: <?php echo esc_html((string)count($s['state']['documents']??array())); ?> pagine/articoli pubblici non protetti; <?php echo esc_html((string)count($s['state']['menu']??array())); ?> voci menu principale (incl. sottoelementi); <?php echo esc_html((string)count($s['state']['plugins']??array())); ?> componenti plugin; <?php echo esc_html((string)count($s['state']['themes']??array())); ?> temi. Nessun testo dei contenuti o query URL esportato.</p>
    <?php if ($s['problems']) : ?><ul><?php foreach ($s['problems'] as $problem) : ?><li><?php echo esc_html($problem); ?></li><?php endforeach; ?></ul><?php endif; ?>
    <details <?php echo $report['failed_checks']?'open':''; ?>><summary>Controlli obbligatori di riferimento (locali)</summary><table class="widefat striped"><tbody><?php foreach ($s['checks'] as $name=>$ok) : ?><tr><th scope="row"><?php echo esc_html($name); ?></th><td><?php echo esc_html($ok?'Presente':'Mancante / da verificare'); ?></td></tr><?php endforeach; ?></tbody></table><p>browser_in_progetti verifica il vero href editoriale sulla pagina <a href="<?php echo esc_url(home_url('/progetti-2/')); ?>">Progetti</a>; browser_menu include le voci figlie, non la loro accessibilità visiva. browser_senza_autocollegamento richiede di rimuovere l’eventuale blocco che rimanda alla stessa pagina Browser. I link GitHub non sono interrogati.</p></details>
    <?php if (!($s['checks']['menu_senza_oggetti_mancanti']??true)||!($s['checks']['contenuto_senza_link_locali_mancanti']??true)) : ?><details open><summary>Riferimenti locali mancanti da riesaminare</summary><ul><?php foreach ($s['state']['menu']??array() as $key=>$row) : if ($row['diagnosis']==='missing'&&$row['effective_retained']) : ?><li>Voce menu ID <?php echo esc_html((string)$key); ?></li><?php endif; endforeach; foreach ($s['state']['documents']??array() as $key=>$row) : if ($row['local_links']['missing']>0) : ?><li><?php echo esc_html($row['slug'].' (ID '.$key.') · link locali mancanti: '.$row['local_links']['missing']); ?></li><?php endif; endforeach; ?></ul></details><?php endif; ?>
    <?php if ($report['delta']) : ?><h4>Confronto con il riferimento: <?php echo esc_html((string)$report['delta']['total']); ?> elementi variati</h4>
    <table class="widefat striped"><thead><tr><th>Ambito</th><th>Aggiunti</th><th>Rimossi</th><th>Modificati</th></tr></thead><tbody><?php foreach ($report['delta']['counts'] as $group=>$c) : ?><tr><th scope="row"><?php echo esc_html($group); ?></th><td><?php echo esc_html((string)$c['added']); ?></td><td><?php echo esc_html((string)$c['removed']); ?></td><td><?php echo esc_html((string)$c['changed']); ?></td></tr><?php endforeach; ?></tbody></table>
    <?php if ($report['delta']['total']) : ?><details><summary>Dettaglio variazioni (prime 100; esportazione completa)</summary><table class="widefat striped"><thead><tr><th>Ambito</th><th>Identificativo</th><th>Variazione</th><th>Campi</th></tr></thead><tbody><?php foreach (array_slice($report['delta']['changes'],0,100) as $change) : ?><tr><td><?php echo esc_html($change['group']); ?></td><td><?php echo esc_html($change['key']); ?></td><td><?php echo esc_html(array('added'=>'Aggiunto','removed'=>'Rimosso','changed'=>'Modificato')[$change['kind']]); ?></td><td><?php echo esc_html(implode(', ',array_slice($change['fields'],0,20))); ?></td></tr><?php endforeach; ?></tbody></table></details><p>Una differenza non dimostra una regressione: riesaminare il cambiamento.</p><?php endif; endif; ?>
    <p><a class="button" href="<?php echo esc_url(add_query_arg('page','pensai-link-guard',admin_url('tools.php'))); ?>">Verifica ora</a></p>
    <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>"><input type="hidden" name="action" value="pensai_sg_ar_export"><?php wp_nonce_field('pensai_sg_ar_export'); ?><?php submit_button('Esporta riferimento e confronto JSON','secondary','submit',false); ?></form>
    <?php if ($can_freeze) : ?>
      <h4><?php echo esc_html($b?'Promuovi nuovo stato verificato':'Congela primo stato di riferimento'); ?></h4>
      <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>"><input type="hidden" name="action" value="pensai_sg_ar_freeze"><input type="hidden" name="ar_expected" value="<?php echo esc_attr($s['sha256']); ?>"><input type="hidden" name="ar_baseline" value="<?php echo esc_attr($b?$b['id']:''); ?>"><?php wp_nonce_field('pensai_sg_ar_freeze'); ?>
      <p><label><input type="checkbox" required name="ar_backup" value="1"> Dichiaro di avere un backup completo recuperabile e conservato fuori dal sito.</label></p>
      <p><label><input type="checkbox" required name="ar_public" value="1"> Ho verificato la navigazione pubblica (anche sottomenu), pagine Browser, Progetti, Demo e link, senza intervenire sul sito durante l’acquisizione.</label></p>
      <p><label><input type="checkbox" required name="ar_risk" value="1"> Ho riesaminato alternative, mitigazioni e limiti e accetto motivatamente i rischi residui: non sono nulli. Il riferimento non autorizza interventi automatici.</label></p>
      <?php submit_button($b?'Promuovi stato verificato':'Congela stato di riferimento','primary','submit',false); ?></form>
    <?php elseif (count($r['baselines'])>=PENSAI_AR_MAX_BASELINES) : ?><p>Registro pieno: esporta e conserva i riferimenti; puoi archiviare soltanto quelli storici.</p>
    <?php elseif (!$s['complete']||$report['failed_checks']) : ?><p><strong>Congelamento sospeso:</strong> completa i controlli locali e il collaudo pubblico. Puoi comunque esportare la diagnosi.</p>
    <?php elseif ($b&&$b['sha256']!==$s['sha256']) : ?><p><strong>Promozione sospesa:</strong> serve un caso RC4 antiregressione con revisione approvata, rischio residuo positivo e post-check dell’impronta attuale. Nessun giudizio viene prodotto da WordPress.</p>
    <?php endif; ?>
    <?php if ($b&&$s['complete']&&$report['status']!=='COINCIDE_LOCALMENTE'&&count($history)<PENSAI_SG_MAX_CASES) : ?>
    <h4>Decisione sulle variazioni — motore RC4 originale</h4><p>Esporta una bozza con impronte e contatori locali, senza valori stimati né attestazioni. I campi del rischio restano ignoti; un rischio dichiarato nullo non consente l’approvazione di un caso antiregressione. RC5 è un candidato separato, non attivato qui.</p>
    <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>"><input type="hidden" name="action" value="pensai_sg_export"><input type="hidden" name="ar_context" value="1"><input type="hidden" name="ar_baseline" value="<?php echo esc_attr($b['id']); ?>"><input type="hidden" name="ar_expected" value="<?php echo esc_attr($s['sha256']); ?>"><?php wp_nonce_field('pensai_sg_export'); ?>
    <p><label>Scadenza <input type="date" name="deadline" required min="<?php echo esc_attr(wp_date('Y-m-d')); ?>" value="<?php echo esc_attr(wp_date('Y-m-d',time()+7*DAY_IN_SECONDS)); ?>"></label> <label>Priorità <select name="priority"><option value="LOW">Bassa</option><option value="MEDIUM" selected>Media</option><option value="HIGH">Alta</option><option value="CRITICAL">Critica</option></select></label></p><p><label><input type="checkbox" name="confirm_export" value="1" required> Confermo l’esportazione della bozza tecnica, senza dati personali o credenziali.</label></p><?php submit_button('Esporta caso RC4 antiregressione','secondary','submit',false); ?></form><?php endif; ?>
    <?php if (count($r['baselines'])>1) : ?><details><summary>Riferimenti storici (non sostituiti automaticamente)</summary><ul><?php foreach ($r['baselines'] as $id=>$baseline) : ?><li><?php echo esc_html(($id===$r['active']?'ATTIVO · ':'STORICO · ').$baseline['created_at'].' · '.$id); ?></li><?php endforeach; ?></ul><form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>"><input type="hidden" name="action" value="pensai_sg_ar_archive"><?php wp_nonce_field('pensai_sg_ar_archive'); ?><label>Riferimento storico <select name="ar_archive_id" required><?php foreach ($r['baselines'] as $id=>$baseline) : if ($id===$r['active']) { continue; } ?><option value="<?php echo esc_attr($id); ?>"><?php echo esc_html($baseline['created_at'].' · '.$id); ?></option><?php endforeach; ?></select></label><p><label><input type="checkbox" name="ar_archive_confirm" value="1" required> Ho esportato e conservato il riferimento e confermo la rimozione definitiva del solo riferimento storico locale.</label></p><?php submit_button('Archivia e rimuovi riferimento storico','secondary','submit',false); ?></form></details><?php endif; ?>
    </div><hr>
    <?php
}
