<?php
/**
 * Single character template.
 *
 * @package AI_Keiba_Lab
 */

get_header();

while (have_posts()) :
	the_post();
	$post_id             = get_the_ID();
	$role_ja             = aikl_get_meta($post_id, 'role_ja');
	$role_en             = aikl_get_meta($post_id, 'role_en');
	$researcher_number   = aikl_get_meta($post_id, 'researcher_number');
	$specialty           = aikl_get_meta($post_id, 'specialty');
	$quote               = aikl_get_meta($post_id, 'quote');
	$profile_intro       = aikl_get_meta($post_id, 'profile_intro', get_the_excerpt());
	$metric_badges       = aikl_character_metric_badges($post_id);
	$detail_cards        = aikl_character_detail_cards($post_id);
	$parameter_bars      = aikl_character_parameter_bars($post_id);
	$latest_articles     = new WP_Query(
		array(
			'post_type'      => 'race_prediction',
			'posts_per_page' => 4,
			'meta_key'       => '_aikl_linked_character_id',
			'meta_value'     => (string) $post_id,
			'orderby'        => 'date',
			'order'          => 'DESC',
		)
	);
	?>
	<section class="page-header character-profile-header">
		<div class="container">
			<?php aikl_render_breadcrumbs(); ?>
		</div>
	</section>

	<section class="character-profile-hero">
		<div class="container character-profile-hero__inner">
			<aside class="character-profile-card">
				<div class="character-profile-card__media">
					<?php if (has_post_thumbnail()) : ?>
						<?php the_post_thumbnail('aikl-portrait'); ?>
					<?php else : ?>
						<div class="character-profile-card__fallback"></div>
					<?php endif; ?>
				</div>
				<div class="character-profile-card__body">
					<div class="character-profile-card__meta">
						<?php if ($role_ja) : ?>
							<span class="character-profile-card__role"><?php echo esc_html($role_ja); ?></span>
						<?php endif; ?>
						<?php if ($role_en) : ?>
							<p class="character-profile-card__role-en"><?php echo esc_html($role_en); ?></p>
						<?php endif; ?>
					</div>
					<?php if ($profile_intro) : ?>
						<p class="character-profile-card__intro"><?php echo esc_html($profile_intro); ?></p>
					<?php endif; ?>
				</div>
			</aside>

			<div class="character-profile-main">
				<div class="character-profile-heading">
					<div class="character-profile-heading__badge">
						<span><?php esc_html_e('AI RESEARCHER PROFILE', 'ai-keiba-lab'); ?></span>
						<span class="character-profile-heading__divider"></span>
						<span><?php echo esc_html(sprintf(__('研究員ナンバー: %s', 'ai-keiba-lab'), $researcher_number ?: '--')); ?></span>
					</div>
					<div class="character-profile-heading__name-row">
						<h1><?php the_title(); ?></h1>
						<?php if ($role_en) : ?>
							<p class="character-profile-heading__name-en"><?php echo esc_html($role_en); ?></p>
						<?php endif; ?>
					</div>
					<?php if ($specialty) : ?>
						<p class="character-profile-heading__specialty"><?php echo esc_html(sprintf(__('専門分野: %s', 'ai-keiba-lab'), $specialty)); ?></p>
					<?php endif; ?>
				</div>

				<?php if ($quote) : ?>
					<blockquote class="character-profile-quote"><?php echo esc_html($quote); ?></blockquote>
				<?php endif; ?>

				<div class="character-profile-details">
					<h2 class="character-profile-section-title"><?php esc_html_e('研究員詳細', 'ai-keiba-lab'); ?></h2>
					<div class="character-profile-details__grid">
						<?php if ($detail_cards) : ?>
							<?php foreach ($detail_cards as $card) : ?>
								<article class="character-detail-card">
									<p class="character-detail-card__label"><?php echo esc_html($card['label']); ?></p>
									<p class="character-detail-card__title"><?php echo esc_html($card['title']); ?></p>
									<?php if (! empty($card['body'])) : ?>
										<p class="character-detail-card__body"><?php echo esc_html($card['body']); ?></p>
									<?php endif; ?>
								</article>
							<?php endforeach; ?>
						<?php else : ?>
							<article class="character-detail-card">
								<p class="character-detail-card__label"><?php esc_html_e('プロフィール', 'ai-keiba-lab'); ?></p>
								<p class="character-detail-card__title"><?php the_title(); ?></p>
								<p class="character-detail-card__body"><?php echo esc_html($profile_intro); ?></p>
							</article>
						<?php endif; ?>
					</div>
				</div>

				<?php if ($parameter_bars) : ?>
					<div class="character-parameter-panel">
						<p class="character-parameter-panel__title"><?php esc_html_e('AI予想特性パラメータ', 'ai-keiba-lab'); ?></p>
						<div class="character-parameter-panel__grid">
							<?php foreach ($parameter_bars as $parameter) : ?>
								<div class="character-parameter">
									<div class="character-parameter__head">
										<span><?php echo esc_html($parameter['label']); ?></span>
										<strong><?php echo esc_html($parameter['percent']); ?>%</strong>
									</div>
									<div class="character-parameter__track">
										<div class="character-parameter__fill" style="width: <?php echo esc_attr($parameter['percent']); ?>%;"></div>
									</div>
								</div>
							<?php endforeach; ?>
						</div>
					</div>
				<?php endif; ?>
			</div>
		</div>
	</section>

	<section class="character-article-section">
		<div class="container">
			<div class="top-content-column__label">
				<span></span>
				<p class="top-section__eyebrow"><?php esc_html_e('COLUMNS & ARTICLES', 'ai-keiba-lab'); ?></p>
			</div>
			<h2 class="character-article-section__title"><?php echo esc_html(sprintf(__('%sの最新執筆記事', 'ai-keiba-lab'), get_the_title())); ?></h2>
			<?php if ($metric_badges) : ?>
				<div class="character-article-section__filters">
					<?php foreach ($metric_badges as $badge) : ?>
						<span class="character-stat-badge character-stat-badge--<?php echo esc_attr($badge['tone']); ?>">
							<?php echo esc_html($badge['label'] . ' ' . $badge['value']); ?>
						</span>
					<?php endforeach; ?>
				</div>
			<?php endif; ?>

			<div class="character-article-grid">
				<?php if ($latest_articles->have_posts()) : ?>
					<?php while ($latest_articles->have_posts()) : $latest_articles->the_post(); ?>
						<?php
						$article_id      = get_the_ID();
						$race_grade      = aikl_get_meta($article_id, 'race_grade', 'RACE');
						$race_date       = aikl_get_meta($article_id, 'race_date');
						$race_number     = aikl_get_meta($article_id, 'race_number');
						$race_surface    = aikl_get_meta($article_id, 'race_surface');
						$race_distance   = aikl_get_meta($article_id, 'race_distance');
						$race_picks      = array_slice(aikl_race_pick_entries($article_id), 0, 3);
						$confidence      = max(0, min(100, (int) aikl_get_meta($article_id, 'race_confidence_score', '75')));
						$confidence_tone = aikl_race_score_tone($confidence);
						$confidence_text = '中';

						if ($confidence >= 80) {
							$confidence_text = '高';
						} elseif ($confidence < 60) {
							$confidence_text = '低';
						}
						?>
						<article <?php post_class('character-article-card'); ?>>
							<a class="character-article-card__link" href="<?php the_permalink(); ?>">
								<div class="character-article-card__thumb">
									<?php if (has_post_thumbnail()) : ?>
										<?php the_post_thumbnail('large'); ?>
									<?php else : ?>
										<div class="character-article-card__thumb-fallback"></div>
									<?php endif; ?>
									<span class="character-article-card__grade"><?php echo esc_html($race_grade); ?></span>
									<?php if ($race_date) : ?>
										<p class="character-article-card__date"><?php echo esc_html($race_date); ?></p>
									<?php endif; ?>
								</div>
								<div class="character-article-card__body">
									<div class="character-article-card__headline">
										<div>
											<h3><?php the_title(); ?></h3>
											<p class="character-article-card__course"><?php echo esc_html(trim($race_surface . ' ' . $race_distance)); ?></p>
										</div>
										<?php if ($race_number) : ?>
											<span class="character-article-card__chip"><?php echo esc_html($race_number); ?></span>
										<?php endif; ?>
									</div>

									<div class="character-article-card__picks">
										<?php foreach ($race_picks as $index => $pick) : ?>
											<div class="character-article-pick">
												<span class="character-article-pick__mark"><?php echo esc_html($pick['mark'] ?? '・'); ?></span>
												<span class="character-article-pick__horse-number character-article-pick__horse-number--<?php echo esc_attr($pick['tone'] ?? 'neutral'); ?>"><?php echo esc_html($index + 1); ?></span>
												<span class="character-article-pick__horse"><?php echo esc_html($pick['horse']); ?></span>
												<?php if (! empty($pick['confidence'])) : ?>
													<span class="character-article-pick__odds"><?php echo esc_html($pick['confidence']); ?></span>
												<?php elseif (! empty($pick['note'])) : ?>
													<span class="character-article-pick__odds"><?php echo esc_html($pick['note']); ?></span>
												<?php endif; ?>
											</div>
										<?php endforeach; ?>
									</div>

									<div class="character-article-card__footer">
										<div class="character-article-card__confidence">
											<div class="character-article-card__confidence-head">
												<span><?php esc_html_e('予想精度', 'ai-keiba-lab'); ?></span>
												<span class="character-article-card__confidence-pill character-article-card__confidence-pill--<?php echo esc_attr($confidence_tone); ?>">
													<?php echo esc_html($confidence_text . ' ' . $confidence . '%'); ?>
												</span>
											</div>
											<div class="character-article-card__confidence-track">
												<div class="character-article-card__confidence-fill character-article-card__confidence-fill--<?php echo esc_attr($confidence_tone); ?>" style="width: <?php echo esc_attr($confidence); ?>%;"></div>
											</div>
										</div>
										<span class="character-article-card__cta"><?php esc_html_e('詳細を見る', 'ai-keiba-lab'); ?></span>
									</div>
								</div>
							</a>
						</article>
					<?php endwhile; ?>
					<?php wp_reset_postdata(); ?>
				<?php else : ?>
					<div class="character-article-empty">
						<p><?php esc_html_e('この研究員に紐づく予想記事はまだありません。', 'ai-keiba-lab'); ?></p>
					</div>
				<?php endif; ?>
			</div>
		</div>
	</section>
	<?php
endwhile;

get_footer();
