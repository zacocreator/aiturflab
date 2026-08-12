<?php
/**
 * Theme bootstrap for AI Keiba Lab.
 *
 * @package AI_Keiba_Lab
 */

if (! defined('AIKL_THEME_VERSION')) {
	define('AIKL_THEME_VERSION', '0.1.0');
}

if (! defined('AIKL_THEME_DIR')) {
	define('AIKL_THEME_DIR', get_template_directory());
}

if (! defined('AIKL_THEME_URI')) {
	define('AIKL_THEME_URI', get_template_directory_uri());
}

require_once AIKL_THEME_DIR . '/inc/theme-setup.php';
require_once AIKL_THEME_DIR . '/inc/template-tags.php';
require_once AIKL_THEME_DIR . '/inc/post-types.php';
require_once AIKL_THEME_DIR . '/inc/meta-boxes.php';
