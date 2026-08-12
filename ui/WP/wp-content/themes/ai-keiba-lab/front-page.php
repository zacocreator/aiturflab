<?php
/**
 * Front page template.
 *
 * @package AI_Keiba_Lab
 */

get_header();

$front_page_id = (int) get_queried_object_id();
$hero_image_id = (int) get_theme_mod('aikl_home_hero_image', 0);

if (! $hero_image_id && $front_page_id > 0) {
	$hero_image_id = (int) get_post_thumbnail_id($front_page_id);
}

$race_query = new WP_Query(
	array(
		'post_type'      => 'race_prediction',
		'posts_per_page' => 3,
	)
);

$character_query = new WP_Query(
	array(
		'post_type'      => 'character',
		'posts_per_page' => 4,
	)
);

$latest_posts = get_posts(
	array(
		'post_type'      => 'post',
		'posts_per_page' => 4,
		'post_status'    => 'publish',
	)
);

$media_posts   = array_slice($latest_posts, 0, 2);
$article_posts = array_slice($latest_posts, 2, 2);
?>
<section class="top-hero">
	<div class="container top-hero__inner">
		<div class="top-hero__copy">
			<div class="hero-badge">
				<span class="hero-badge__label"><?php esc_html_e('NEXT GENERATION PREDICTION', 'ai-keiba-lab'); ?></span>
				<span class="hero-badge__divider"></span>
				<span class="hero-badge__sub"><?php esc_html_e('統計学 × 人工知能', 'ai-keiba-lab'); ?></span>
			</div>

			<div class="top-hero__heading">
				<h1 class="top-hero__title">
					<?php esc_html_e('AIの頭脳で、', 'ai-keiba-lab'); ?><br>
					<span><?php esc_html_e('ターフを制す。', 'ai-keiba-lab'); ?></span>
				</h1>
				<p class="top-hero__lead"><?php esc_html_e('個性豊かなAI研究員たちが、最新の統計モデルとパドック映像解析から驚異的なスピードで最適な買い目を算出。データと直感が、今ここに融合する。', 'ai-keiba-lab'); ?></p>
			</div>

			<div class="top-hero__actions">
				<a class="hero-action hero-action--primary" href="<?php echo esc_url(get_post_type_archive_link('race_prediction') ?: home_url('/races/')); ?>">
					<span><?php esc_html_e('今週のメイン予想をチェック', 'ai-keiba-lab'); ?></span>
					<span aria-hidden="true">▷</span>
				</a>
				<a class="hero-action hero-action--secondary" href="<?php echo esc_url(get_post_type_archive_link('character') ?: home_url('/researchers/')); ?>">
					<span><?php esc_html_e('研究員カタログ', 'ai-keiba-lab'); ?></span>
					<span aria-hidden="true">▷</span>
				</a>
			</div>
		</div>

		<div class="top-hero__visual">
			<?php if ($hero_image_id) : ?>
				<?php echo wp_get_attachment_image($hero_image_id, 'full', false, array('class' => 'top-hero__image')); ?>
			<?php else : ?>
				<div class="top-hero__placeholder">
					<div class="top-hero__placeholder-mark">AI</div>
					<p><?php esc_html_e('ホームページのアイキャッチ画像を設定すると、ここに表示されます。', 'ai-keiba-lab'); ?></p>
				</div>
			<?php endif; ?>
		</div>
	</div>
</section>

<section class="top-section">
	<div class="container">
		<div class="top-section__header">
			<p class="top-section__eyebrow"><?php esc_html_e('PICK UP RACE', 'ai-keiba-lab'); ?></p>
			<h2 class="top-section__title"><?php esc_html_e('注目レース予想', 'ai-keiba-lab'); ?></h2>
		</div>

		<div class="top-race-grid">
			<?php if ($race_query->have_posts()) : ?>
				<?php while ($race_query->have_posts()) : $race_query->the_post(); ?>
					<?php
					$post_id       = get_the_ID();
					$race_grade    = aikl_get_meta($post_id, 'race_grade');
					$race_surface  = aikl_get_meta($post_id, 'race_surface');
					$race_distance = aikl_get_meta($post_id, 'race_distance');
					$race_status   = aikl_get_meta($post_id, 'race_status_label', __('予想公開中', 'ai-keiba-lab'));
					$race_date     = aikl_get_meta($post_id, 'race_date');
					$race_number   = aikl_get_meta($post_id, 'race_number');
					$race_venue    = aikl_get_meta($post_id, 'race_venue');
					?>
					<article <?php post_class('top-race-card'); ?>>
						<a class="top-race-card__link" href="<?php the_permalink(); ?>">
							<div class="top-race-card__head">
								<div class="top-race-card__meta">
									<span class="top-race-card__grade"><?php echo esc_html($race_grade ?: 'G1'); ?></span>
									<span class="top-race-card__course"><?php echo esc_html(trim($race_surface . ' ' . $race_distance)); ?></span>
								</div>
								<div class="top-race-card__status">
									<span class="top-race-card__status-dot"></span>
									<span><?php echo esc_html($race_status); ?></span>
								</div>
							</div>
							<div class="top-race-card__body">
								<h3><?php the_title(); ?></h3>
								<p><?php echo esc_html(sprintf(__('開催日時: %1$s %2$s 発走', 'ai-keiba-lab'), $race_date, $race_number)); ?></p>
								<div class="top-race-card__footer">
									<span><?php esc_html_e('開催場:', 'ai-keiba-lab'); ?></span>
									<strong><?php echo esc_html($race_venue); ?></strong>
								</div>
							</div>
						</a>
					</article>
				<?php endwhile; ?>
			<?php endif; ?>
			<?php wp_reset_postdata(); ?>
		</div>
	</div>
</section>

<section class="top-section top-section--bordered">
	<div class="container">
		<div class="top-section__header">
			<p class="top-section__eyebrow"><?php esc_html_e('AI RESEARCHERS', 'ai-keiba-lab'); ?></p>
			<h2 class="top-section__title"><?php esc_html_e('個性豊かなAI研究員紹介', 'ai-keiba-lab'); ?></h2>
		</div>

		<div class="top-member-grid">
			<?php if ($character_query->have_posts()) : ?>
				<?php while ($character_query->have_posts()) : $character_query->the_post(); ?>
					<?php
					$post_id      = get_the_ID();
					$role_ja      = aikl_get_meta($post_id, 'role_ja');
					$specialty    = aikl_get_meta($post_id, 'specialty');
					$quote        = aikl_get_meta($post_id, 'quote');
					$thumbnail_id = get_post_thumbnail_id($post_id);
					?>
					<article <?php post_class('top-member-card'); ?>>
						<a class="top-member-card__link" href="<?php the_permalink(); ?>">
							<div class="top-member-card__visual">
								<?php if ($thumbnail_id) : ?>
									<?php echo wp_get_attachment_image($thumbnail_id, 'aikl-card', false, array('class' => 'top-member-card__image')); ?>
								<?php else : ?>
									<div class="top-member-card__fallback"></div>
								<?php endif; ?>
								<span class="top-member-card__role"><?php echo esc_html($role_ja); ?></span>
							</div>
							<div class="top-member-card__body">
								<h3><?php the_title(); ?></h3>
								<p class="top-member-card__specialty"><?php echo esc_html($specialty); ?></p>
								<p class="top-member-card__quote"><?php echo esc_html($quote ?: get_the_excerpt()); ?></p>
							</div>
						</a>
					</article>
				<?php endwhile; ?>
			<?php endif; ?>
			<?php wp_reset_postdata(); ?>
		</div>
	</div>
</section>

<section class="top-section top-section--bordered">
	<div class="container">
		<div class="top-section__header">
			<p class="top-section__eyebrow"><?php esc_html_e('LATEST CONTENT', 'ai-keiba-lab'); ?></p>
			<h2 class="top-section__title"><?php esc_html_e('最新コンテンツ情報', 'ai-keiba-lab'); ?></h2>
		</div>

		<div class="top-content-columns">
			<div class="top-content-column">
				<div class="top-content-column__label">
					<span></span>
					<strong><?php esc_html_e('PICKUP CONTENT', 'ai-keiba-lab'); ?></strong>
				</div>
				<div class="top-content-list top-content-list--media">
					<?php foreach ($media_posts as $media_post) : ?>
						<?php
						$categories   = get_the_category($media_post->ID);
						$thumbnail_id = get_post_thumbnail_id($media_post->ID);
						?>
						<article class="top-media-item">
							<a class="top-media-item__link" href="<?php echo esc_url(get_permalink($media_post)); ?>">
								<div class="top-media-item__thumb">
									<?php if ($thumbnail_id) : ?>
										<?php echo wp_get_attachment_image($thumbnail_id, 'aikl-card'); ?>
									<?php else : ?>
										<div class="top-media-item__poster">
											<span>AI HORSE ANALYTICS</span>
										</div>
									<?php endif; ?>
								</div>
								<div class="top-media-item__body">
									<h3><?php echo esc_html(get_the_title($media_post)); ?></h3>
									<div class="top-media-item__meta">
										<span><?php echo esc_html(get_the_date('Y.m.d', $media_post)); ?></span>
										<span><?php echo esc_html($categories ? $categories[0]->name : __('コラム', 'ai-keiba-lab')); ?></span>
									</div>
								</div>
							</a>
						</article>
					<?php endforeach; ?>

					<?php for ($i = count($media_posts); $i < 2; $i++) : ?>
						<article class="top-media-item top-media-item--placeholder">
							<div class="top-media-item__link">
								<div class="top-media-item__thumb">
									<div class="top-media-item__poster">
										<span>COMING SOON</span>
									</div>
								</div>
								<div class="top-media-item__body">
									<h3><?php esc_html_e('コンテンツを追加するとここに表示されます。', 'ai-keiba-lab'); ?></h3>
									<div class="top-media-item__meta">
										<span><?php esc_html_e('準備中', 'ai-keiba-lab'); ?></span>
									</div>
								</div>
							</div>
						</article>
					<?php endfor; ?>
				</div>
			</div>

			<div class="top-content-column">
				<div class="top-content-column__label">
					<span></span>
					<strong><?php esc_html_e('LATEST ARTICLES', 'ai-keiba-lab'); ?></strong>
				</div>
				<div class="top-content-list top-content-list--article">
					<?php foreach ($article_posts as $article_post) : ?>
						<?php $categories = get_the_category($article_post->ID); ?>
						<article class="top-article-item">
							<a class="top-article-item__link" href="<?php echo esc_url(get_permalink($article_post)); ?>">
								<div class="top-article-item__meta">
									<span class="top-article-item__category"><?php echo esc_html($categories ? $categories[0]->name : __('コラム', 'ai-keiba-lab')); ?></span>
									<span class="top-article-item__date"><?php echo esc_html(get_the_date('Y.m.d', $article_post)); ?></span>
								</div>
								<h3><?php echo esc_html(get_the_title($article_post)); ?></h3>
							</a>
						</article>
					<?php endforeach; ?>

					<?php for ($i = count($article_posts); $i < 2; $i++) : ?>
						<article class="top-article-item top-article-item--placeholder">
							<div class="top-article-item__link">
								<div class="top-article-item__meta">
									<span class="top-article-item__category"><?php esc_html_e('準備中', 'ai-keiba-lab'); ?></span>
								</div>
								<h3><?php esc_html_e('記事を追加するとここに表示されます。', 'ai-keiba-lab'); ?></h3>
							</div>
						</article>
					<?php endfor; ?>
				</div>
			</div>
		</div>
	</div>
</section>
<?php
get_footer();
