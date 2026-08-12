<?php
/**
 * Single post template.
 *
 * @package AI_Keiba_Lab
 */

get_header();

while (have_posts()) :
	the_post();
	$post_id          = get_the_ID();
	$category         = aikl_post_primary_category($post_id);
	$profile          = aikl_post_character_profile($post_id);
	$related_posts    = aikl_related_posts($post_id, 3);
	$profile_link     = ! empty($profile['id']) ? get_permalink($profile['id']) : '';
	$read_time        = aikl_post_read_time($post_id);
	$published_label  = get_the_date('Y年n月j日');
	?>
	<section class="page-header blog-single-header">
		<div class="container">
			<?php aikl_render_breadcrumbs(); ?>
		</div>
	</section>

	<section class="blog-single-section">
		<div class="container">
			<article class="blog-single-card">
				<div class="blog-single-card__hero">
					<?php if (has_post_thumbnail()) : ?>
						<?php the_post_thumbnail('large'); ?>
					<?php else : ?>
						<div class="blog-single-card__hero-fallback"></div>
					<?php endif; ?>
				</div>

				<div class="blog-single-card__body">
					<header class="blog-single-card__header">
						<?php if ($category instanceof WP_Term) : ?>
							<span class="blog-single-card__category"><?php echo esc_html($category->name); ?></span>
						<?php endif; ?>
						<h1><?php the_title(); ?></h1>
						<div class="blog-single-card__meta">
							<div class="blog-author-inline">
								<div class="blog-author-inline__avatar">
									<?php if (! empty($profile['thumbnail_html'])) : ?>
										<?php echo $profile['thumbnail_html']; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?>
									<?php else : ?>
										<span class="blog-author-inline__avatar-fallback"><?php echo esc_html(mb_substr($profile['name'], 0, 1)); ?></span>
									<?php endif; ?>
								</div>
								<p class="blog-author-inline__name"><?php echo esc_html($profile['name']); ?></p>
							</div>
							<p><?php echo esc_html($published_label); ?></p>
							<p>&bull;</p>
							<p><?php echo esc_html(sprintf(__('読了時間: %s', 'ai-keiba-lab'), $read_time)); ?></p>
						</div>
					</header>

					<div class="blog-single-card__divider"></div>

					<div class="blog-single-article editor-content">
						<?php the_content(); ?>
					</div>

					<?php if ($related_posts) : ?>
						<div class="blog-related-links">
							<div class="blog-related-links__title-row">
								<span></span>
								<p><?php esc_html_e('関連コンテンツ', 'ai-keiba-lab'); ?></p>
							</div>
							<div class="blog-related-links__list">
								<?php foreach ($related_posts as $related_post) : ?>
									<a class="blog-related-links__item" href="<?php echo esc_url(get_permalink($related_post)); ?>">
										<span><?php echo esc_html(get_the_title($related_post)); ?></span>
										<strong>&rsaquo;</strong>
									</a>
								<?php endforeach; ?>
							</div>
						</div>
					<?php endif; ?>

					<div class="blog-author-profile">
						<div class="blog-author-profile__avatar">
							<?php if (! empty($profile['thumbnail_html'])) : ?>
								<?php echo $profile['thumbnail_html']; // phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped ?>
							<?php else : ?>
								<span class="blog-author-profile__avatar-fallback"><?php echo esc_html(mb_substr($profile['name'], 0, 1)); ?></span>
							<?php endif; ?>
						</div>
						<div class="blog-author-profile__body">
							<div class="blog-author-profile__head">
								<p class="blog-author-profile__name"><?php echo esc_html($profile['name']); ?></p>
								<?php if (! empty($profile['role'])) : ?>
									<p class="blog-author-profile__role"><?php echo esc_html($profile['role']); ?></p>
								<?php endif; ?>
							</div>
							<p class="blog-author-profile__text"><?php echo esc_html($profile['intro'] ?: get_bloginfo('description')); ?></p>
							<?php if ($profile_link) : ?>
								<a class="blog-author-profile__link" href="<?php echo esc_url($profile_link); ?>"><?php esc_html_e('研究員プロフィールを見る >', 'ai-keiba-lab'); ?></a>
							<?php endif; ?>
						</div>
					</div>
				</div>
			</article>

			<?php if ($related_posts) : ?>
				<section class="blog-single-related">
					<div class="blog-single-related__title-row">
						<span></span>
						<h2><?php esc_html_e('関連コラム', 'ai-keiba-lab'); ?></h2>
					</div>
					<div class="blog-single-related__grid">
						<?php foreach ($related_posts as $related_post) : ?>
							<?php
							$related_id       = $related_post->ID;
							$related_category = aikl_post_primary_category($related_id);
							$related_profile  = aikl_post_character_profile($related_id);
							?>
							<article class="blog-related-card">
								<a class="blog-related-card__link" href="<?php echo esc_url(get_permalink($related_id)); ?>">
									<div class="blog-related-card__media">
										<?php if (has_post_thumbnail($related_id)) : ?>
											<?php echo get_the_post_thumbnail($related_id, 'medium_large'); ?>
										<?php else : ?>
											<div class="blog-related-card__fallback"></div>
										<?php endif; ?>
									</div>
									<div class="blog-related-card__body">
										<div class="blog-related-card__meta">
											<?php if ($related_category instanceof WP_Term) : ?>
												<span class="blog-badge"><?php echo esc_html($related_category->name); ?></span>
											<?php endif; ?>
											<p><?php echo esc_html($related_profile['name']); ?></p>
										</div>
										<h3><?php echo esc_html(get_the_title($related_id)); ?></h3>
									</div>
								</a>
							</article>
						<?php endforeach; ?>
					</div>
				</section>
			<?php endif; ?>
		</div>
	</section>
	<?php
endwhile;

get_footer();
