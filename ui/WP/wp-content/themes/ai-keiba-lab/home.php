<?php
/**
 * Blog archive template.
 *
 * @package AI_Keiba_Lab
 */

get_header();

$heading          = aikl_archive_heading();
$categories       = get_categories(array('hide_empty' => true));
$current_category = is_category() ? get_queried_object() : null;
$posts            = $wp_query->posts;
$is_first_page    = ! is_paged() && ! is_category() && ! is_tag() && ! is_search();
$featured_post    = ($is_first_page && ! empty($posts)) ? array_shift($posts) : null;
?>
<section class="page-header blog-archive-header">
	<div class="container">
		<?php aikl_render_breadcrumbs(); ?>
		<div class="blog-archive-intro">
			<?php get_template_part('template-parts/section', 'header', $heading); ?>
			<p class="blog-archive-intro__body"><?php esc_html_e('AI競馬研究部の研究員たちが注目の視点で綴る、競馬分析コラム。データ分析からトレンド考察まで幅広くお届けします。', 'ai-keiba-lab'); ?></p>
		</div>

		<?php if ($categories) : ?>
			<div class="blog-category-chips">
				<a class="blog-category-chip <?php echo ! $current_category ? 'is-active' : ''; ?>" href="<?php echo esc_url(get_permalink(get_option('page_for_posts')) ?: home_url('/')); ?>"><?php esc_html_e('全て', 'ai-keiba-lab'); ?></a>
				<?php foreach ($categories as $category) : ?>
					<a class="blog-category-chip <?php echo ($current_category && (int) $current_category->term_id === (int) $category->term_id) ? 'is-active' : ''; ?>" href="<?php echo esc_url(get_category_link($category)); ?>"><?php echo esc_html($category->name); ?></a>
				<?php endforeach; ?>
			</div>
		<?php endif; ?>
	</div>
</section>

<section class="blog-archive-section">
	<div class="container">
		<?php if ($featured_post instanceof WP_Post) : ?>
			<?php
			$featured_id       = $featured_post->ID;
			$featured_category = aikl_post_primary_category($featured_id);
			$featured_profile  = aikl_post_character_profile($featured_id);
			?>
			<article class="blog-featured-card">
				<a class="blog-featured-card__link" href="<?php echo esc_url(get_permalink($featured_id)); ?>">
					<div class="blog-featured-card__media">
						<?php if (has_post_thumbnail($featured_id)) : ?>
							<?php echo get_the_post_thumbnail($featured_id, 'large'); ?>
						<?php else : ?>
							<div class="blog-featured-card__fallback"></div>
						<?php endif; ?>
					</div>
					<div class="blog-featured-card__body">
						<div class="blog-featured-card__meta">
							<div class="blog-featured-card__tags">
								<span class="blog-badge blog-badge--featured"><?php esc_html_e('RECOMMEND', 'ai-keiba-lab'); ?></span>
								<?php if ($featured_category instanceof WP_Term) : ?>
									<span class="blog-badge"><?php echo esc_html($featured_category->name); ?></span>
								<?php endif; ?>
							</div>
							<span class="blog-featured-card__date"><?php echo esc_html(get_the_date('Y.m.d', $featured_id)); ?></span>
						</div>
						<h2><?php echo esc_html(get_the_title($featured_id)); ?></h2>
						<p class="blog-featured-card__excerpt"><?php echo esc_html(get_the_excerpt($featured_id)); ?></p>
						<div class="blog-featured-card__footer">
							<div class="blog-author-inline">
								<div class="blog-author-inline__avatar">
									<?php if (! empty($featured_profile['thumbnail_html'])) : ?>
										<?php echo $featured_profile['thumbnail_html']; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?>
									<?php else : ?>
										<span class="blog-author-inline__avatar-fallback"><?php echo esc_html(mb_substr($featured_profile['name'], 0, 1)); ?></span>
									<?php endif; ?>
								</div>
								<div class="blog-author-inline__copy">
									<p class="blog-author-inline__name"><?php echo esc_html($featured_profile['name']); ?></p>
									<?php if (! empty($featured_profile['specialty'])) : ?>
										<p class="blog-author-inline__role"><?php echo esc_html($featured_profile['specialty']); ?></p>
									<?php endif; ?>
								</div>
							</div>
							<span class="blog-link-inline"><?php esc_html_e('記事をすべて読む', 'ai-keiba-lab'); ?></span>
						</div>
					</div>
				</a>
			</article>
		<?php endif; ?>

		<div class="blog-archive-divider">
			<h2><?php esc_html_e('すべてのコラム', 'ai-keiba-lab'); ?></h2>
			<div class="blog-archive-divider__line"></div>
		</div>

		<?php if (! empty($posts)) : ?>
			<div class="blog-card-grid">
				<?php foreach ($posts as $post) : setup_postdata($post); ?>
					<?php
					$post_id   = get_the_ID();
					$category  = aikl_post_primary_category($post_id);
					$profile   = aikl_post_character_profile($post_id);
					?>
					<article <?php post_class('blog-card'); ?>>
						<a class="blog-card__link" href="<?php the_permalink(); ?>">
							<div class="blog-card__media">
								<?php if (has_post_thumbnail()) : ?>
									<?php the_post_thumbnail('large'); ?>
								<?php else : ?>
									<div class="blog-card__fallback"></div>
								<?php endif; ?>
							</div>
							<div class="blog-card__body">
								<div class="blog-card__meta">
									<?php if ($category instanceof WP_Term) : ?>
										<span class="blog-badge"><?php echo esc_html($category->name); ?></span>
									<?php endif; ?>
									<span class="blog-card__date"><?php echo esc_html(get_the_date('Y.m.d')); ?></span>
								</div>
								<h3><?php the_title(); ?></h3>
								<p class="blog-card__excerpt"><?php echo esc_html(get_the_excerpt()); ?></p>
								<div class="blog-card__footer">
									<div class="blog-author-inline blog-author-inline--compact">
										<div class="blog-author-inline__avatar">
											<?php if (! empty($profile['thumbnail_html'])) : ?>
												<?php echo $profile['thumbnail_html']; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?>
											<?php else : ?>
												<span class="blog-author-inline__avatar-fallback"><?php echo esc_html(mb_substr($profile['name'], 0, 1)); ?></span>
											<?php endif; ?>
										</div>
										<p class="blog-author-inline__name"><?php echo esc_html($profile['name']); ?></p>
									</div>
									<span class="blog-link-inline"><?php esc_html_e('続きを読む', 'ai-keiba-lab'); ?></span>
								</div>
							</div>
						</a>
					</article>
				<?php endforeach; ?>
				<?php wp_reset_postdata(); ?>
			</div>
		<?php else : ?>
			<div class="blog-empty-state">
				<p><?php esc_html_e('コラムはまだありません。', 'ai-keiba-lab'); ?></p>
			</div>
		<?php endif; ?>

		<?php
		the_posts_pagination(
			array(
				'mid_size'           => 2,
				'prev_text'          => '&lsaquo;',
				'next_text'          => '&rsaquo;',
				'screen_reader_text' => __('投稿ナビゲーション', 'ai-keiba-lab'),
				'class'              => 'blog-pagination',
			)
		);
		?>
	</div>
</section>
<?php
get_footer();
