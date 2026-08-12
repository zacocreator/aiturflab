<?php
/**
 * Custom post types and taxonomies.
 *
 * @package AI_Keiba_Lab
 */

function aikl_register_post_types(): void {
	register_post_type(
		'race_prediction',
		array(
			'labels'       => array(
				'name'          => __('Race Predictions', 'ai-keiba-lab'),
				'singular_name' => __('Race Prediction', 'ai-keiba-lab'),
			),
			'public'       => true,
			'has_archive'  => true,
			'menu_icon'    => 'dashicons-chart-line',
			'show_in_rest' => true,
			'rewrite'      => array('slug' => 'races'),
			'supports'     => array('title', 'editor', 'excerpt', 'thumbnail', 'custom-fields'),
		)
	);

	register_post_type(
		'character',
		array(
			'labels'       => array(
				'name'          => __('Characters', 'ai-keiba-lab'),
				'singular_name' => __('Character', 'ai-keiba-lab'),
			),
			'public'       => true,
			'has_archive'  => true,
			'menu_icon'    => 'dashicons-groups',
			'show_in_rest' => true,
			'rewrite'      => array('slug' => 'researchers'),
			'supports'     => array('title', 'editor', 'excerpt', 'thumbnail'),
		)
	);

	register_taxonomy(
		'race_status',
		'race_prediction',
		array(
			'labels'       => array(
				'name'          => __('Race Statuses', 'ai-keiba-lab'),
				'singular_name' => __('Race Status', 'ai-keiba-lab'),
			),
			'public'       => true,
			'hierarchical' => false,
			'show_in_rest' => true,
			'rewrite'      => array('slug' => 'race-status'),
		)
	);

	register_taxonomy(
		'character_role',
		'character',
		array(
			'labels'       => array(
				'name'          => __('Character Roles', 'ai-keiba-lab'),
				'singular_name' => __('Character Role', 'ai-keiba-lab'),
			),
			'public'       => true,
			'hierarchical' => false,
			'show_in_rest' => true,
			'rewrite'      => array('slug' => 'character-role'),
		)
	);
}
add_action('init', 'aikl_register_post_types');
