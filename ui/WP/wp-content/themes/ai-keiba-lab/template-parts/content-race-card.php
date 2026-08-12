<?php
/**
 * Race card partial.
 *
 * @package AI_Keiba_Lab
 */

$post_id     = get_the_ID();
$race_date   = aikl_get_meta($post_id, 'race_date');
$race_grade  = aikl_get_meta($post_id, 'race_grade');
$race_venue  = aikl_get_meta($post_id, 'race_venue');
$race_number = aikl_get_meta($post_id, 'race_number');
$status      = aikl_get_meta($post_id, 'race_status_label', __('予想公開中', 'ai-keiba-lab'));
$status_slug = sanitize_title($status);
?>
<article <?php post_class('card race-card'); ?>>
	<a class="race-card__link" href="<?php the_permalink(); ?>">
		<div class="race-card__head">
			<span class="pill"><?php echo esc_html($race_grade ?: __('RACE', 'ai-keiba-lab')); ?></span>
			<span class="race-card__status race-card__status--<?php echo esc_attr($status_slug); ?>"><?php echo esc_html($status); ?></span>
		</div>
		<h3><?php the_title(); ?></h3>
		<p class="race-card__meta"><?php echo esc_html(trim($race_venue . ' ' . $race_number)); ?></p>
		<p class="race-card__meta"><?php echo esc_html($race_date); ?></p>
		<p><?php echo esc_html(get_the_excerpt()); ?></p>
	</a>
</article>
