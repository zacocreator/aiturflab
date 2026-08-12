<?php
/**
 * Character card partial.
 *
 * @package AI_Keiba_Lab
 */

$post_id   = get_the_ID();
$role_ja   = aikl_get_meta($post_id, 'role_ja');
$role_en   = aikl_get_meta($post_id, 'role_en');
$specialty = aikl_get_meta($post_id, 'specialty');
$quote     = aikl_get_meta($post_id, 'quote', get_the_excerpt());
$badges    = aikl_character_metric_badges($post_id);
?>
<article <?php post_class('character-card'); ?>>
	<a class="character-card__link" href="<?php the_permalink(); ?>">
		<div class="character-card__media">
			<?php if (has_post_thumbnail()) : ?>
				<?php the_post_thumbnail('aikl-card'); ?>
			<?php else : ?>
				<div class="character-card__fallback"></div>
			<?php endif; ?>
			<?php if ($role_ja) : ?>
				<span class="character-card__role"><?php echo esc_html($role_ja); ?></span>
			<?php endif; ?>
		</div>
		<div class="character-card__body">
			<div class="character-card__title-group">
				<h3><?php the_title(); ?></h3>
				<?php if ($role_en) : ?>
					<p class="character-card__name-en"><?php echo esc_html($role_en); ?></p>
				<?php endif; ?>
			</div>
			<?php if ($specialty) : ?>
				<p class="character-card__meta"><?php echo esc_html($specialty); ?></p>
			<?php endif; ?>
			<?php if ($quote) : ?>
				<p class="character-card__quote"><?php echo esc_html($quote); ?></p>
			<?php endif; ?>
			<?php if ($badges) : ?>
				<div class="character-card__stats">
					<?php foreach ($badges as $badge) : ?>
						<span class="character-stat-badge character-stat-badge--<?php echo esc_attr($badge['tone']); ?>">
							<?php echo esc_html($badge['label'] . ' ' . $badge['value']); ?>
						</span>
					<?php endforeach; ?>
				</div>
			<?php endif; ?>
			<span class="character-card__cta"><?php esc_html_e('詳細を見る', 'ai-keiba-lab'); ?></span>
		</div>
	</a>
</article>
