<?php
/**
 * Race archive template.
 *
 * @package AI_Keiba_Lab
 */

get_header();

$filters        = aikl_race_archive_filters();
$selected_date  = $filters['selected_date'];
$selected_venue = $filters['selected_venue'];
$archive_url    = get_post_type_archive_link('race_prediction') ?: home_url('/races/');
$agents         = array_values(array_filter(
	aikl_get_agent_characters(4),
	static function (array $agent): bool {
		return ! empty($agent['id']);
	}
));
$date_index     = array_search($selected_date, $filters['dates'], true);
$future_date    = false !== $date_index && isset($filters['dates'][ $date_index - 1 ]) ? $filters['dates'][ $date_index - 1 ] : '';
$past_date      = false !== $date_index && isset($filters['dates'][ $date_index + 1 ]) ? $filters['dates'][ $date_index + 1 ] : '';
$visible_dates  = $filters['dates'];

if (empty($agents)) {
	$agents[] = array(
		'id'   => 0,
		'name' => 'AI Agent',
	);
}

$agent_count = count($agents);

if (count($visible_dates) > 3 && false !== $date_index) {
	$start_index = max(0, $date_index - 1);

	if (($start_index + 3) > count($visible_dates)) {
		$start_index = count($visible_dates) - 3;
	}

	$visible_dates = array_slice($visible_dates, $start_index, 3);
}

$query_args = array(
	'post_type'      => 'race_prediction',
	'post_status'    => 'publish',
	'posts_per_page' => -1,
	'meta_key'       => '_aikl_race_number',
	'orderby'        => 'meta_value',
	'order'          => 'ASC',
);

$meta_query = array('relation' => 'AND');

if ($selected_date) {
	$meta_query[] = array(
		'key'   => '_aikl_race_date',
		'value' => $selected_date,
	);
}

if ($selected_venue) {
	$meta_query[] = array(
		'key'   => '_aikl_race_venue',
		'value' => $selected_venue,
	);
}

if (count($meta_query) > 1) {
	$query_args['meta_query'] = $meta_query;
}

$prediction_posts = get_posts($query_args);
$race_groups      = array();

foreach ($prediction_posts as $prediction_post) {
	$post_id   = (int) $prediction_post->ID;
	$title     = get_the_title($post_id);
	$race_key  = implode('|', array(aikl_get_meta($post_id, 'race_date'), aikl_get_meta($post_id, 'race_venue'), aikl_get_meta($post_id, 'race_number'), $title));
	$writer_id = aikl_get_prediction_character_id($post_id);

	if (! isset($race_groups[ $race_key ])) {
		$race_groups[ $race_key ] = array(
			'representative_id' => $post_id,
			'posts'             => array(),
			'by_character'      => array(),
			'unassigned'        => array(),
		);
	}

	$race_groups[ $race_key ]['posts'][] = $post_id;

	if ($writer_id > 0) {
		$race_groups[ $race_key ]['by_character'][ $writer_id ] = $post_id;
	} else {
		$race_groups[ $race_key ]['unassigned'][] = $post_id;
	}
}

$race_groups = array_values($race_groups);

usort(
	$race_groups,
	static function (array $left, array $right): int {
		$left_id      = (int) ($left['representative_id'] ?? 0);
		$right_id     = (int) ($right['representative_id'] ?? 0);
		$left_number  = aikl_race_number_sort_value(aikl_get_meta($left_id, 'race_number'));
		$right_number = aikl_race_number_sort_value(aikl_get_meta($right_id, 'race_number'));

		if ($left_number !== $right_number) {
			return $left_number <=> $right_number;
		}

		return strnatcasecmp(get_the_title($left_id), get_the_title($right_id));
	}
);

$first_group = $race_groups[0] ?? null;
$first_post  = $first_group ? (int) $first_group['representative_id'] : 0;
$update_time = $first_post ? aikl_get_meta($first_post, 'race_update_time', 'AM 08:45') : 'AM 08:45';
$notice      = $first_post ? aikl_get_meta($first_post, 'race_notice') : '';
$surface     = $first_post ? aikl_get_meta($first_post, 'race_surface') : '';
$weather     = $first_post ? aikl_get_race_scalar_meta($first_post, 'race_weather', '', 'race_weather_track') : '';
$track       = $first_post ? aikl_get_race_scalar_meta($first_post, 'race_track_condition', '', 'race_weather_track') : '';
$condition   = trim($weather . '・' . $track, '・');

if ('' === $condition) {
	$condition = $first_post ? aikl_race_meta_value($first_post, array('天候/馬場', '馬場状態', '馬場'), '良') : '良';
}

$banner_text = $notice ?: sprintf(
	/* translators: 1: venue 2: surface 3: condition */
	__('本日の%s競馬場・%s・%s / AI予想データ更新済み', 'ai-keiba-lab'),
	$selected_venue ?: __('中央', 'ai-keiba-lab'),
	$surface ?: __('芝', 'ai-keiba-lab'),
	$condition ?: __('良', 'ai-keiba-lab')
);
?>
<section class="race-archive-hero">
	<div class="container">
		<?php aikl_render_breadcrumbs(); ?>
		<div class="race-archive-hero__row">
			<div class="race-archive-hero__intro">
				<h1 class="race-archive-hero__title"><?php esc_html_e('レースの出馬表', 'ai-keiba-lab'); ?></h1>
			</div>
			<?php if ($filters['dates']) : ?>
				<div class="race-date-switcher" aria-label="<?php esc_attr_e('Race Date Tabs', 'ai-keiba-lab'); ?>">
					<?php if ($future_date) : ?>
						<a class="race-date-switcher__arrow" href="<?php echo esc_url(add_query_arg(array('date' => $future_date), $archive_url)); ?>" aria-label="<?php esc_attr_e('Newer Race Date', 'ai-keiba-lab'); ?>">&lsaquo;</a>
					<?php else : ?>
						<span class="race-date-switcher__arrow is-disabled" aria-hidden="true">&lsaquo;</span>
					<?php endif; ?>
					<?php foreach ($visible_dates as $date) : ?>
						<a class="race-date-switcher__chip<?php echo $date === $selected_date ? ' is-active' : ''; ?>" href="<?php echo esc_url(add_query_arg(array('date' => $date), $archive_url)); ?>">
							<?php echo esc_html(aikl_format_race_tab_date($date)); ?>
						</a>
					<?php endforeach; ?>
					<?php if ($past_date) : ?>
						<a class="race-date-switcher__arrow" href="<?php echo esc_url(add_query_arg(array('date' => $past_date), $archive_url)); ?>" aria-label="<?php esc_attr_e('Older Race Date', 'ai-keiba-lab'); ?>">&rsaquo;</a>
					<?php else : ?>
						<span class="race-date-switcher__arrow is-disabled" aria-hidden="true">&rsaquo;</span>
					<?php endif; ?>
				</div>
			<?php endif; ?>
		</div>

		<?php if (! empty($filters['venues_by_date'][ $selected_date ])) : ?>
			<div class="race-venue-tabs" aria-label="<?php esc_attr_e('Racecourse Tabs', 'ai-keiba-lab'); ?>">
				<?php foreach ($filters['venues_by_date'][ $selected_date ] as $venue) : ?>
					<a class="race-venue-tabs__item<?php echo $venue === $selected_venue ? ' is-active' : ''; ?>" href="<?php echo esc_url(add_query_arg(array('date' => $selected_date, 'venue' => $venue), $archive_url)); ?>">
						<span class="race-venue-tabs__name"><?php echo esc_html($venue . ' (' . aikl_race_venue_english($venue) . ')'); ?></span>
						<span class="race-venue-tabs__badge"><?php echo esc_html(count($race_groups)); ?>R</span>
					</a>
				<?php endforeach; ?>
			</div>
		<?php endif; ?>
	</div>
</section>

<section class="race-archive-content">
	<div class="container">
		<div class="race-info-banner">
			<div class="race-info-banner__message">
				<span class="race-info-banner__dot" aria-hidden="true"></span>
				<span><?php echo esc_html($banner_text); ?></span>
			</div>
			<div class="race-info-banner__time"><?php echo esc_html(sprintf(__('最終更新: %s', 'ai-keiba-lab'), $update_time)); ?></div>
		</div>

		<div class="race-table-card" style="<?php echo esc_attr('--race-agent-count: ' . $agent_count . ';'); ?>">
			<div class="race-table-card__header">
				<div><?php esc_html_e('レース', 'ai-keiba-lab'); ?></div>
				<div><?php esc_html_e('レース名', 'ai-keiba-lab'); ?></div>
				<?php foreach ($agents as $agent) : ?>
					<div class="race-table-card__agent-head">
						<span class="race-table-card__agent-head-full"><?php echo esc_html($agent['name']); ?></span>
						<span class="race-table-card__agent-head-short"><?php echo esc_html(mb_substr($agent['name'], 0, 1)); ?></span>
					</div>
				<?php endforeach; ?>
			</div>

			<?php if ($race_groups) : ?>
				<?php foreach ($race_groups as $index => $group) : ?>
					<?php
					$representative_id = (int) $group['representative_id'];
					$is_finalized      = aikl_race_is_finalized($representative_id);
					$unassigned        = $group['unassigned'];
					?>
					<article class="race-table-row<?php echo $is_finalized ? ' is-finalized' : ''; ?>">
						<div class="race-table-row__race">
							<span class="race-number-badge"><?php echo esc_html(aikl_get_meta($representative_id, 'race_number', ($index + 1) . 'R')); ?></span>
							<?php if ($is_finalized) : ?>
								<span class="race-table-row__flag"><?php esc_html_e('確定', 'ai-keiba-lab'); ?></span>
							<?php endif; ?>
						</div>
						<div class="race-table-row__meta">
							<span class="race-table-row__title"><?php echo esc_html(get_the_title($representative_id)); ?></span>
							<p class="race-table-row__sub"><?php echo esc_html(trim(aikl_get_race_scalar_meta($representative_id, 'race_post_time', aikl_race_meta_value($representative_id, array('発走時刻', '発走'))) . '発走 / ' . aikl_get_meta($representative_id, 'race_surface') . ' ' . aikl_get_meta($representative_id, 'race_distance'))); ?></p>
						</div>

						<?php foreach ($agents as $agent_index => $agent) : ?>
							<?php
							$prediction_id = 0;

							if ($agent['id'] > 0 && isset($group['by_character'][ $agent['id'] ])) {
								$prediction_id = (int) $group['by_character'][ $agent['id'] ];
							} elseif (isset($unassigned[ $agent_index ])) {
								$prediction_id = (int) $unassigned[ $agent_index ];
							}

							$top_pick = $prediction_id ? (aikl_race_pick_entries($prediction_id)[0] ?? null) : null;
							$archive_pick_display = $top_pick ? aikl_race_archive_confidence_display((int) $top_pick['percent']) : null;
							?>
							<div class="race-agent-cell">
								<div class="race-agent-cell__label"><?php echo esc_html($agent['name']); ?></div>
								<?php if ($prediction_id && $top_pick) : ?>
									<?php $result_text = aikl_race_find_result_for_horse($prediction_id, $top_pick['horse']); ?>
									<a class="race-agent-cell__link" href="<?php echo esc_url(get_permalink($prediction_id)); ?>">
										<div class="race-agent-cell__inner race-agent-cell__inner--<?php echo esc_attr($archive_pick_display['tone']); ?>">
											<span class="race-agent-cell__mark"><?php echo esc_html($archive_pick_display['mark']); ?></span>
											<div class="race-agent-cell__body">
												<div class="race-agent-cell__horse"><?php echo esc_html($top_pick['horse']); ?></div>
												<div class="race-agent-cell__meta">
													<span><?php echo esc_html($is_finalized ? '着順' : '自信度'); ?></span>
													<span class="race-agent-cell__score"><?php echo esc_html($is_finalized ? ($result_text ?: $top_pick['note']) : '約' . $top_pick['percent'] . '%'); ?></span>
												</div>
											</div>
										</div>
									</a>
								<?php elseif ($prediction_id) : ?>
									<a class="race-agent-cell__link" href="<?php echo esc_url(get_permalink($prediction_id)); ?>">
										<div class="race-agent-cell__inner race-agent-cell__inner--empty">
											<span class="race-agent-cell__placeholder"><?php esc_html_e('準備中', 'ai-keiba-lab'); ?></span>
										</div>
									</a>
								<?php else : ?>
									<div class="race-agent-cell__inner race-agent-cell__inner--empty">
										<span class="race-agent-cell__placeholder"><?php esc_html_e('予想なし', 'ai-keiba-lab'); ?></span>
									</div>
								<?php endif; ?>
							</div>
						<?php endforeach; ?>
					</article>
				<?php endforeach; ?>
			<?php else : ?>
				<div class="race-table-empty"><?php esc_html_e('該当するレース予想はまだありません。', 'ai-keiba-lab'); ?></div>
			<?php endif; ?>
		</div>
	</div>
</section>
<?php
get_footer();
