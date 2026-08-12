<?php
/**
 * Theme header.
 *
 * @package AI_Keiba_Lab
 */

$brand = aikl_site_brand();
?><!doctype html>
<html <?php language_attributes(); ?>>
<head>
	<meta charset="<?php bloginfo('charset'); ?>">
	<meta name="viewport" content="width=device-width, initial-scale=1">
	<?php wp_head(); ?>
</head>
<body <?php body_class(); ?>>
<?php wp_body_open(); ?>
<div class="site-shell">
	<header class="site-header">
		<div class="site-header__inner container">
			<a class="brand" href="<?php echo esc_url(home_url('/')); ?>">
				<span class="brand__mark brand__mark--omega">Ω</span>
				<span class="brand__text">
					<span class="brand__title"><?php echo esc_html($brand['header_english']); ?></span>
					<span class="brand__subtitle brand__subtitle--jp"><?php echo esc_html($brand['name']); ?></span>
				</span>
			</a>

			<button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-navigation">
				<span class="nav-toggle__line"></span>
				<span class="nav-toggle__line"></span>
				<span class="nav-toggle__line"></span>
				<span class="screen-reader-text"><?php esc_html_e('Toggle navigation', 'ai-keiba-lab'); ?></span>
			</button>

			<nav id="site-navigation" class="site-nav" aria-label="<?php esc_attr_e('Primary Navigation', 'ai-keiba-lab'); ?>">
				<ul class="site-nav__list">
					<?php foreach (aikl_primary_menu_items() as $item) : ?>
						<li class="site-nav__item"><a href="<?php echo esc_url($item['url']); ?>"><?php echo esc_html($item['label']); ?></a></li>
					<?php endforeach; ?>
				</ul>
			</nav>

			<div class="site-header__status">
				<span class="live-pill"><span class="live-pill__dot"></span><?php esc_html_e('LIVE', 'ai-keiba-lab'); ?></span>
				<span class="site-header__status-text"><?php esc_html_e('本日の予想配信中', 'ai-keiba-lab'); ?></span>
			</div>
		</div>
	</header>
	<main class="site-main">
