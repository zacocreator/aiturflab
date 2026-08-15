<?php
/**
 * Theme setup and asset registration.
 *
 * @package AI_Keiba_Lab
 */

function aikl_theme_setup(): void {
	load_theme_textdomain('ai-keiba-lab', AIKL_THEME_DIR . '/languages');

	add_theme_support('title-tag');
	add_theme_support('post-thumbnails');
	add_theme_support(
		'html5',
		array(
			'search-form',
			'comment-form',
			'comment-list',
			'gallery',
			'caption',
			'script',
			'style',
		)
	);
	add_theme_support(
		'custom-logo',
		array(
			'height'      => 64,
			'width'       => 64,
			'flex-height' => true,
			'flex-width'  => true,
		)
	);

	register_nav_menus(
		array(
			'primary' => __('Primary Navigation', 'ai-keiba-lab'),
			'footer'  => __('Footer Navigation', 'ai-keiba-lab'),
		)
	);

	add_image_size('aikl-card', 820, 520, true);
	add_image_size('aikl-portrait', 880, 1100, true);
}
add_action('after_setup_theme', 'aikl_theme_setup');

function aikl_enqueue_assets(): void {
	$theme_css_path = AIKL_THEME_DIR . '/assets/css/theme.css';
	$theme_js_path  = AIKL_THEME_DIR . '/assets/js/theme.js';

	wp_enqueue_style(
		'aikl-fonts',
		'https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Noto+Sans+JP:wght@400;500;700;900&family=Outfit:wght@400;600;700;800;900&display=swap',
		array(),
		null
	);

	wp_enqueue_style(
		'aikl-theme',
		AIKL_THEME_URI . '/assets/css/theme.css',
		array('aikl-fonts'),
		file_exists($theme_css_path) ? (string) filemtime($theme_css_path) : AIKL_THEME_VERSION
	);

	wp_enqueue_script(
		'aikl-theme',
		AIKL_THEME_URI . '/assets/js/theme.js',
		array(),
		file_exists($theme_js_path) ? (string) filemtime($theme_js_path) : AIKL_THEME_VERSION,
		true
	);
}
add_action('wp_enqueue_scripts', 'aikl_enqueue_assets');

function aikl_customize_register(WP_Customize_Manager $wp_customize): void {
	$wp_customize->add_section(
		'aikl_homepage',
		array(
			'title'    => __('AI Keiba Lab Homepage', 'ai-keiba-lab'),
			'priority' => 30,
		)
	);

	$wp_customize->add_setting(
		'aikl_home_hero_image',
		array(
			'type'              => 'theme_mod',
			'sanitize_callback' => 'absint',
			'default'           => 0,
		)
	);

	$wp_customize->add_control(
		new WP_Customize_Media_Control(
			$wp_customize,
			'aikl_home_hero_image',
			array(
				'label'       => __('Top Hero Image', 'ai-keiba-lab'),
				'description' => __('Used for the homepage hero image when the site front page is displayed.', 'ai-keiba-lab'),
				'section'     => 'aikl_homepage',
				'mime_type'   => 'image',
			)
		)
	);
}
add_action('customize_register', 'aikl_customize_register');

function aikl_body_classes(array $classes): array {
	if (is_singular('race_prediction')) {
		$classes[] = 'is-race-page';
	}

	if (is_singular('character')) {
		$classes[] = 'is-character-page';
	}

	return $classes;
}
add_filter('body_class', 'aikl_body_classes');
