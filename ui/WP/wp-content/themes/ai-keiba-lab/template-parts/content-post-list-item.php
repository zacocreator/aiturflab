<?php
/**
 * Blog list item partial.
 *
 * @package AI_Keiba_Lab
 */
?>
<article <?php post_class('content-list__item card'); ?>>
	<a class="content-list__link" href="<?php the_permalink(); ?>">
		<div class="content-list__copy">
			<p class="eyebrow"><?php echo esc_html(get_the_date()); ?></p>
			<h3><?php the_title(); ?></h3>
			<p><?php echo esc_html(get_the_excerpt()); ?></p>
		</div>
		<div class="content-list__arrow" aria-hidden="true">→</div>
	</a>
</article>
