<?php
/**
 * Plugin Name: PENSAI Site Guardian
 * Description: Link Guard, antiregressione locale, Ecosystem Registry documentale e scambio di casi PENSAI MCDA RC4. Nessun motore duplicato o intervento automatico.
 * Version: 3.1.0
 * Requires at least: 6.2
 * Requires PHP: 7.4
 * Author: PENSAI
 * License: GPL-2.0-or-later
 * Text Domain: pensai-link-guard
 */

if ( ! defined( 'ABSPATH' ) ) { exit; }

/** Mapping verificato sulle pagine pubbliche di pensai.eu. */
function pensai_lg_legacy_map() {
    return array(
        1001 => array( 'Chi siamo', 'chi-siamo-2' ),
        1002 => array( 'Costituzione', 'costituzione-2' ),
        1004 => array( 'Moduli', 'moduli-2' ),
        1005 => array( 'Uso dell’intelligenza artificiale', 'uso-dell-intelligenza-artificiale-2' ),
        1006 => array( 'Accademia', 'accademia-2' ),
        1007 => array( 'Laboratorio', 'laboratorio-2' ),
        1008 => array( 'Enciclopedia', 'enciclopedia-2' ),
        1009 => array( 'Patrimonio sapienziale', 'patrimonio-sapienziale-2' ),
        1011 => array( 'Governance normativa', 'governance-normativa-2' ),
        1012 => array( 'PensAI Antideriva', 'pensai-antideriva-2' ),
        1013 => array( 'Note e limiti', 'note-e-limiti-2' ),
        1014 => array( 'Collaborazioni', 'collaborazioni-2' ),
    );
}

/** Evita modifiche accidentali su un altro dominio o sito WordPress. */
function pensai_lg_is_pensai() {
    $host = strtolower( (string) wp_parse_url( home_url('/'), PHP_URL_HOST ) );
    return in_array( $host, array('pensai.eu', 'www.pensai.eu'), true );
}

/** Accetta soltanto l'host del portale (incluso il suo alias www). */
function pensai_lg_same_host( $host ) {
    return in_array( strtolower((string) $host), array('pensai.eu','www.pensai.eu'), true );
}

/**
 * Estrae unicamente /?page_id=ID (o la sua forma assoluta/relativa).
 * Non interpreta parametri addizionali, URL esterne, frammenti, porte o credenziali.
 */
function pensai_lg_legacy_id( $url ) {
    if ( ! pensai_lg_is_pensai() || ! is_string($url) || '' === $url ) { return 0; }
    $parts = wp_parse_url( $url );
    if ( ! is_array($parts) || empty($parts['query']) || isset($parts['fragment']) || isset($parts['user']) || isset($parts['pass']) || isset($parts['port']) ) { return 0; }
    if ( isset($parts['host']) && ! pensai_lg_same_host($parts['host']) ) { return 0; }
    if ( isset($parts['scheme']) && ( ! in_array(strtolower($parts['scheme']),array('http','https'),true) || empty($parts['host']) ) ) { return 0; }
    $home_path = rtrim( (string) wp_parse_url(home_url('/'), PHP_URL_PATH), '/' );
    $path = isset($parts['path']) ? rtrim($parts['path'],'/') : '';
    if ( '' !== $path && $path !== $home_path ) { return 0; }
    if ( isset($parts['path']) && '' === $path && '' !== $home_path ) { return 0; }
    if ( ! preg_match('/^page_id=([0-9]{1,9})$/D', $parts['query'], $matches) ) { return 0; }
    return (int) $matches[1];
}

/** Non sovrascrive un ID storico che sia tornato a identificare una pagina pubblicata. */
function pensai_lg_id_is_live( $id ) {
    $post = get_post( (int) $id );
    return $post instanceof WP_Post && 'page' === $post->post_type && 'publish' === $post->post_status;
}

/** Risolve un riferimento solo se la destinazione è una pagina pubblica reale e locale. */
function pensai_lg_target( $slug ) {
    static $cache = array();
    if ( array_key_exists($slug,$cache) ) { return $cache[$slug]; }
    $cache[$slug] = null;
    $post = get_page_by_path( $slug, OBJECT, 'page' );
    if ( ! ($post instanceof WP_Post) || 'page' !== $post->post_type || 'publish' !== $post->post_status || '' !== (string) $post->post_password ) { return null; }
    $url = get_permalink($post);
    $parts = is_string($url) ? wp_parse_url($url) : false;
    if ( ! is_array($parts) || empty($parts['host']) || ! pensai_lg_same_host($parts['host']) || empty($parts['scheme']) || ! in_array(strtolower($parts['scheme']),array('http','https'),true) || isset($parts['user']) || isset($parts['pass']) || isset($parts['port']) ) { return null; }
    if ( '' === wp_validate_redirect($url,'') ) { return null; }
    $cache[$slug] = array( 'url'=>$url, 'id'=>(int) $post->ID );
    return $cache[$slug];
}

/** Aggiorna solo la copia usata per il rendering, senza salvare il menu. */
function pensai_lg_set_menu_target( $item, $target ) {
    $result = clone $item;
    $result->url = $target['url'];
    $current = (int) get_queried_object_id() === $target['id'];
    $result->current = $current;
    $result->classes = array_values( array_diff( isset($item->classes) ? (array) $item->classes : array(), array('current-menu-item','current_page_item') ) );
    if ( $current ) { $result->classes[] = 'current-menu-item'; }
    return $result;
}

/** 12 link storici + eliminazione visiva del solo riferimento Pubblicazioni 207. */
function pensai_lg_repair_menu( $items, $args ) {
    if ( ! pensai_lg_is_pensai() || ! is_array($items) ) { return $items; }
    $map = pensai_lg_legacy_map();
    $out = array();
    $removed = array();
    foreach ( $items as $item ) {
        if ( ! is_object($item) || ! isset($item->url) ) { $out[] = $item; continue; }
        $id = pensai_lg_legacy_id($item->url);
        if ( 207 === $id && ! pensai_lg_id_is_live($id) ) {
            // Conserva l'elemento originale nel database; libera eventuali discendenti dal genitore nascosto.
            if ( isset($item->ID) ) { $removed[(int) $item->ID] = isset($item->menu_item_parent) ? (int) $item->menu_item_parent : 0; }
            continue;
        }
        if ( isset($map[$id]) && ! pensai_lg_id_is_live($id) ) {
            $target = pensai_lg_target($map[$id][1]);
            if ( $target ) { $item = pensai_lg_set_menu_target($item,$target); }
        }
        $out[] = $item;
    }
    if ( $removed ) {
        foreach ( $out as $key=>$item ) {
            if ( ! is_object($item) || ! isset($item->menu_item_parent) ) { continue; }
            $parent = (int) $item->menu_item_parent;
            if ( ! isset($removed[$parent]) ) { continue; }
            $visited = array();
            while ( isset($removed[$parent]) ) {
                if ( isset($visited[$parent]) ) { $parent = 0; break; }
                $visited[$parent] = true;
                $parent = $removed[$parent];
            }
            $copy = clone $item;
            $copy->menu_item_parent = (string) $parent;
            $out[$key] = $copy;
        }
    }
    return $out;
}
add_filter('wp_nav_menu_objects','pensai_lg_repair_menu',20,2);

/** Redirect reversibile dei soli vecchi ID verificati, e soltanto quando WP restituisce 404. */
function pensai_lg_redirect_legacy() {
    if ( ! pensai_lg_is_pensai() || is_admin() || ! is_404() || headers_sent() || ( defined('REST_REQUEST') && REST_REQUEST ) || wp_doing_ajax() ) { return; }
    $method = isset($_SERVER['REQUEST_METHOD']) ? strtoupper((string) $_SERVER['REQUEST_METHOD']) : '';
    if ( ! in_array($method,array('GET','HEAD'),true) || ! isset($_SERVER['REQUEST_URI']) ) { return; }
    $request = wp_unslash((string) $_SERVER['REQUEST_URI']);
    $id = pensai_lg_legacy_id($request);
    $map = pensai_lg_legacy_map();
    if ( ! isset($map[$id]) || pensai_lg_id_is_live($id) ) { return; }
    $target = pensai_lg_target($map[$id][1]);
    if ( ! $target || $id === pensai_lg_legacy_id($target['url']) ) { return; }
    nocache_headers();
    // 302 durante il collaudo: non impone un reindirizzamento permanente ai browser o ai motori di ricerca.
    if ( wp_safe_redirect($target['url'],302,'PENSAI Link Guard') ) { exit; }
}
add_action('template_redirect','pensai_lg_redirect_legacy',1);

/** Registro documentale: eventuale shortcode esplicito, non crea pagine. */
require_once __DIR__ . '/inc/ecosystem-registry.php';

/** Adattatore amministrativo RC4 e Site Freeze. */
if ( is_admin() ) {
    require_once __DIR__ . '/inc/site-guardian.php';
    require_once __DIR__ . '/inc/antiregression.php';
}
