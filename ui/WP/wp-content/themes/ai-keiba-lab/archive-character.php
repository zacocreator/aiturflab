<?php
/**
 * Character archive template.
 *
 * @package AI_Keiba_Lab
 */

get_header();
$heading = aikl_archive_heading();
?>
<section class="page-header character-archive-header">
	<div class="container">
		<?php aikl_render_breadcrumbs(); ?>
		<div class="character-archive-intro">
			<?php get_template_part('template-parts/section', 'header', $heading); ?>
			<p class="character-archive-intro__body"><?php esc_html_e('AI競馬研究部に所属する研究員たちを紹介します。各研究員ごとに得意領域や予想傾向が異なるため、レースごとに違った視点の予想を確認できます。', 'ai-keiba-lab'); ?></p>
		</div>
	</div>
</section>

<section class="section character-archive-section">
	<div class="container">
		<div class="character-card-grid">
			<?php if (have_posts()) : ?>
				<?php while (have_posts()) : the_post(); ?>
					<?php get_template_part('template-parts/content', 'character-card'); ?>
				<?php endwhile; ?>
			<?php else : ?>
				<p><?php esc_html_e('研究員はまだ登録されていません。', 'ai-keiba-lab'); ?></p>
			<?php endif; ?>
		</div>
		<?php the_posts_pagination(); ?>
	</div>
</section>
<?php
get_footer();
