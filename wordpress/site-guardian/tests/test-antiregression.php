<?php
// Test sintetici offline; stub minimi, non ambiente WordPress.
define('ABSPATH', __DIR__);
function add_action(...$args) {}
function wp_json_encode($value, $flags = 0) { return json_encode($value, $flags); }
function wp_parse_url($url) { return parse_url($url); }
function pensai_lg_same_host($host) { return in_array(strtolower($host), ['pensai.eu', 'www.pensai.eu'], true); }
require __DIR__.'/../pensai-link-guard/inc/site-guardian.php';
require __DIR__.'/../pensai-link-guard/inc/antiregression.php';
function check($condition, $name) {
    if (!$condition) { throw new RuntimeException($name); }
    echo "OK: $name\n";
}
check(pensai_sg_ar_href_is('/pensai-browser/', 'https://pensai.eu/pensai-browser'), 'URL interno');
check(pensai_sg_ar_path('https://example.com/pensai-browser/') === null, 'host esterno respinto');
check(pensai_sg_ar_path('/pensai-browser/?id=123') === null, 'query respinta');
$before = ['documents'=>['a'=>['hash'=>'x'],'b'=>['hash'=>'y']]];
$after = ['documents'=>['a'=>['hash'=>'z'],'c'=>['hash'=>'w']]];
$d = pensai_sg_ar_delta($before,$after);
check($d['total']===3 && $d['counts']['documents']===['added'=>1,'removed'=>1,'changed'=>1], 'delta esatto');
check(pensai_sg_ar_delta($before,$before)['total']===0, 'delta identico');
$baseline = ['id'=>'fixture-baseline','state'=>$before,'sha256'=>pensai_sg_ar_hash($before)];
$snapshot = ['state'=>$before,'sha256'=>$baseline['sha256'],'checks'=>['fixture'=>true],'complete'=>true,'problems'=>[]];
$report = pensai_sg_ar_report($snapshot,$baseline);
check($report['status']==='COINCIDE_LOCALMENTE' && $report['risk_level']===null && $report['execution_authorized']===false, 'coincidenza senza attestazione di rischio o autorizzazione');
$snapshot['state']=$after;
$snapshot['sha256']=pensai_sg_ar_hash($after);
check(pensai_sg_ar_report($snapshot,$baseline)['status']==='VARIAZIONI_DA_RIESAMINARE', 'variazione rilevata');
$bad=$snapshot; $bad['checks']['fixture']=false;
check(pensai_sg_ar_report($bad,$baseline)['status']==='REQUISITI_DA_VERIFICARE', 'requisito fallito rilevato');
$bad['complete']=false;
check(pensai_sg_ar_report($bad,$baseline)['status']==='INCOMPLETO', 'inventario incompleto');
$entry=['antiregression'=>['baseline_id'=>$baseline['id'],'baseline_sha256'=>$baseline['sha256']], 'decision'=>['status'=>'RACCOMANDAZIONE','risk_level'=>0.1,'execution_authorized'=>false,'rust'=>'MATCHED'], 'reviews'=>[['status'=>'APPROVATO_DA_UMANO']], 'postchecks'=>[['status'=>'RISOLTO_DICHIARATO','review_count'=>1,'antiregression'=>['baseline_id'=>$baseline['id'],'current_sha256'=>$snapshot['sha256'],'checks_ok'=>true]]]];
check(pensai_sg_ar_can_approve($entry), 'record sintetico coerente');
foreach ([0,null] as $risk) {
    $bad=$entry; $bad['decision']['risk_level']=$risk;
    check(!pensai_sg_ar_can_approve($bad), 'rischio nullo o ignoto respinto');
}
$bad=$entry; $bad['decision']['status']='ASTENSIONE';
check(!pensai_sg_ar_can_approve($bad), 'astensione respinta');
$bad=$entry; $bad['decision']['execution_authorized']=true;
check(!pensai_sg_ar_can_approve($bad), 'esecuzione autorizzata respinta');
check(pensai_sg_ar_promotion_case(['fixture'=>$entry],$baseline,$snapshot)==='fixture', 'promozione con revisione e post-check coerenti');
$bad=$entry; $bad['postchecks'][0]['antiregression']['current_sha256']='stale';
check(pensai_sg_ar_promotion_case(['fixture'=>$bad],$baseline,$snapshot)===null, 'post-check non aggiornato respinto');
$bad=$entry; $bad['reviews']=[];
check(pensai_sg_ar_promotion_case(['fixture'=>$bad],$baseline,$snapshot)===null, 'assenza revisione umana respinta');
