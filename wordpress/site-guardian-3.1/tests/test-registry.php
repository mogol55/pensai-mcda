<?php
// Test offline con minimi stub WP: non simula un'installazione WordPress.
define('ABSPATH', __DIR__);
$domain='https://pensai.eu'; $admin=false; $actions=[]; $shortcodes=[]; $options=[];
function add_action($name,$callback,...$args){global $actions;$actions[$name][]=$callback;}
function add_filter(...$args){}
function add_shortcode($name,$callback){global $shortcodes;$shortcodes[$name]=$callback;}
function is_admin(){return true;}
function home_url($path='/'){global $domain;return $domain.$path;}
function wp_parse_url($url,$component=-1){return parse_url($url,$component);}
function current_user_can($cap){global $admin;return $admin&&$cap==='manage_options';}
function wp_json_encode($v,$flags=0){return json_encode($v,$flags);}
function esc_html($s){return htmlspecialchars((string)$s,ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8');}
function esc_url($s){return esc_html($s);}
function admin_url($s){return 'https://pensai.eu/wp-admin/'.$s;}
function get_option($key,$default=null){global $options;return $options[$key]??$default;}
function update_option(...$args){throw new RuntimeException('Unexpected DB write');}
function add_option(...$args){throw new RuntimeException('Unexpected DB write');}
function wp_remote_get(...$args){throw new RuntimeException('Unexpected HTTP');}
class WP_Error {}
function is_wp_error($v){return $v instanceof WP_Error;}
function check($condition,$name){if(!$condition){throw new RuntimeException($name);}echo "OK: $name\n";}
$root=$argv[1]??(__DIR__.'/../pensai-link-guard');
require $root.'/pensai-link-guard.php';
if (($argv[2]??'')==='invalid') {
    check(pensai_er_load()===null,'file alterato/non valido rifiutato');
    check(strpos(pensai_er_shortcode(),'non disponibile')!==false,'shortcode sospeso se file alterato');
    exit;
}
$data=pensai_er_load();
check(is_array($data)&&pensai_er_validate($data)&&count($data['records'])===18,'manifest canonico, 18 schede');
check(PENSAI_SG_VERSION==='3.1.0'&&PENSAI_ER_VERSION==='1.0.0','versioni indipendenti');
check(PENSAI_AR_STORE==='pensai_sg_antiregression_v3'&&PENSAI_AR_SCHEMA==='pensai-site-baseline-1'&&PENSAI_SG_HISTORY==='pensai_sg_cases_v2','schema e chiavi storici conservati');
check(isset($shortcodes['pensai_ecosystem_registry'])&&$shortcodes['pensai_ecosystem_registry']==='pensai_er_shortcode','shortcode registrato esplicitamente');
$bad=$data;$bad['records'][0]['commit']=str_repeat('a',40);
check(!pensai_er_validate($bad),'commit RC4 diverso rifiutato');
$bad=$data;$bad['records'][1]['status']='CONSOLIDATO';
check(!pensai_er_validate($bad),'motore concorrente promosso rifiutato');
$bad=$data;$bad['records'][1]['gate']='PASS';
check(!pensai_er_validate($bad),'gate PASS rifiutato');
$bad=$data;$bad['records'][1]['id']=$bad['records'][0]['id'];
check(!pensai_er_validate($bad),'ID duplicato rifiutato');
$bad=$data;$bad['records'][1]['refs'][0]['kind']='https://example.com/';
check(!pensai_er_validate($bad),'riferimento esterno rifiutato');
$bad=$data;$bad['records'][1]['note']='<script>alert(1)</script>';
check(!pensai_er_validate($bad),'markup nel manifesto rifiutato');
$bad=$data;$bad['records'][1]['note']="spoof\u{202E}text";
check(!pensai_er_validate($bad),'controlli bidi rifiutati');
$bad=$data;$bad['records'][1]['note']=str_repeat('x',751);
check(!pensai_er_validate($bad),'testo fuori limite rifiutato');
$bad=$data;$bad['observed_on']='2027-02-31';
check(!pensai_er_validate($bad),'data invalida rifiutata');
$bad=$data;$bad['records'][1]['secret']='not allowed';
check(!pensai_er_validate($bad),'campi non previsti rifiutati');
$html=pensai_er_shortcode(['url'=>'https://example.com/'],'<script>ignored</script>');
check(strpos($html,'PENSAI Ecosystem Registry 1.0.0')!==false&&strpos($html,'Beta 4')!==false&&strpos($html,'non si aggiorna automaticamente')!==false,'rendering dichiaratamente documentale');
preg_match_all('/href="([^"]+)"/',$html,$matches);
check(count($matches[1])>=18&& !array_filter($matches[1],function($url){return strpos($url,PENSAI_ER_REPO.'/')!==0;}),'tutti gli href sono del repository fisso');
check(strpos($html,'https://example.com')===false&&strpos($html,'<script>')===false,'attributi/contenuto shortcode ignorati');
$domain='https://other.invalid';
check(pensai_er_shortcode()==='','shortcode inattivo fuori dominio');
$domain='https://pensai.eu';
ob_start();pensai_er_admin_screen();$unauth=ob_get_clean();
check($unauth==='','pannello riservato agli amministratori');
$admin=true;ob_start();pensai_er_admin_screen();$auth=ob_get_clean();
check(strpos($auth,'Integrità locale')!==false&&strpos($auth,'[pensai_ecosystem_registry]')!==false,'anteprima amministrativa e istruzioni');
$id='6f4b8957-6609-4bc3-89e9-30be5bf8c2dc';
$old=['schema'=>PENSAI_AR_SCHEMA,'settings'=>['guardian_version'=>'3.0.0','guardian_files'=>['old.php'=>str_repeat('a',64)]],'documents'=>['1'=>['hash'=>'x']],'menu'=>[],'plugins'=>['plugin:pensai-link-guard/pensai-link-guard.php'=>['version'=>'3.0.0','active'=>true]],'themes'=>[],'theme_code'=>[],'checks'=>['fixture'=>true]];
$baseline=['id'=>$id,'created_at'=>'2027-01-01T15:18:59+00:00','sha256'=>pensai_sg_ar_hash($old),'state'=>$old];
$options[PENSAI_AR_STORE]=['active'=>$id,'baselines'=>[$id=>$baseline]];
$registry=pensai_sg_ar_registry();
check(!is_wp_error($registry)&&pensai_sg_ar_active($registry)===$baseline,'baseline 3.0 sintetica ancora valida');
$new=$old;$new['settings']['guardian_version']='3.1.0';$new['settings']['guardian_files']['inc/ecosystem-registry.json']=PENSAI_ER_SHA256;$new['plugins']['plugin:pensai-link-guard/pensai-link-guard.php']['version']='3.1.0';
$snapshot=['state'=>$new,'sha256'=>pensai_sg_ar_hash($new),'checks'=>$new['checks'],'complete'=>true,'problems'=>[]];
$report=pensai_sg_ar_report($snapshot,$baseline);
check($report['status']==='VARIAZIONI_DA_RIESAMINARE'&&$report['delta']['counts']['settings']['changed']===2&&$report['delta']['counts']['plugins']['changed']===1&&$report['delta']['counts']['documents']['changed']===0,'aggiornamento rilevabile, contenuti invariati');
check($options[PENSAI_AR_STORE]['baselines'][$id]===$baseline&&$report['execution_authorized']===false&&pensai_sg_ar_promotion_case([],$baseline,$snapshot)===null,'nessuna scrittura o promozione automatica');
