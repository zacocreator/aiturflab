<?php
/**
 * Section header partial.
 *
 * @package AI_Keiba_Lab
 */

$eyebrow = $args['eyebrow'] ?? '';
$title   = $args['title'] ?? '';
$body    = $args['body'] ?? '';
?>
<div class="section-header">
	<?php if ($eyebrow) : ?>
		<p class="eyebrow"><?php echo esc_html($eyebrow); ?></p>
	<?php endif; ?>
	<?php if ($title) : ?>
		<h2 class="section-header__title"><?php echo esc_html($title); ?></h2>
	<?php endif; ?>
	<?php if ($body) : ?>
		<p class="section-header__body"><?php echo esc_html($body); ?></p>
	<?php endif; ?>
</div>
