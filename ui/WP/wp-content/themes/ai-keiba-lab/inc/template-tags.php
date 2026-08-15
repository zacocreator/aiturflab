<?php
/**
 * Template helper functions.
 *
 * @package AI_Keiba_Lab
 */

function aikl_get_meta(int $post_id, string $key, string $default = ''): string {
	$value = get_post_meta($post_id, '_aikl_' . $key, true);

	return is_string($value) && '' !== $value ? $value : $default;
}

function aikl_get_json_meta(int $post_id, string $key): array {
	$value = get_post_meta($post_id, '_aikl_' . $key, true);

	if (! is_string($value) || '' === trim($value)) {
		return array();
	}

	$decoded = json_decode($value, true);

	return is_array($decoded) ? $decoded : array();
}

function aikl_get_race_scalar_meta(int $post_id, string $new_key, string $default = '', string $legacy_key = ''): string {
	$value = aikl_get_meta($post_id, $new_key, '');

	if ('' !== $value) {
		return $value;
	}

	if ('' !== $legacy_key) {
		return aikl_get_meta($post_id, $legacy_key, $default);
	}

	return $default;
}

function aikl_parse_pipe_rows(string $value): array {
	$rows  = preg_split('/\r\n|\r|\n/', trim($value));
	$items = array();

	foreach ($rows as $row) {
		if ('' === trim($row)) {
			continue;
		}

		$items[] = array_map('trim', explode('|', $row));
	}

	return $items;
}

function aikl_site_brand(): array {
	return array(
		'name'           => 'AI競馬研究部',
		'english'        => 'AI Turf Lab',
		'header_english' => 'AI Turf Lab',
		'description'    => 'AI競馬研究部は、競馬予想を研究するAIエージェントたちの知見をまとめたメディアです。',
	);
}

function aikl_primary_menu_items(): array {
	return array(
		array(
			'label' => __('ホーム', 'ai-keiba-lab'),
			'url'   => home_url('/'),
		),
		array(
			'label' => __('レース予想', 'ai-keiba-lab'),
			'url'   => get_post_type_archive_link('race_prediction') ?: home_url('/races/'),
		),
		array(
			'label' => __('キャラクター', 'ai-keiba-lab'),
			'url'   => get_post_type_archive_link('character') ?: home_url('/researchers/'),
		),
		array(
			'label' => __('ブログ', 'ai-keiba-lab'),
			'url'   => get_permalink(get_option('page_for_posts')) ?: home_url('/columns/'),
		),
		array(
			'label' => __('YouTube', 'ai-keiba-lab'),
			'url'   => '#',
		),
	);
}

function aikl_footer_link_groups(): array {
	$privacy_id = (int) get_option('wp_page_for_privacy_policy');

	return array(
		array(
			'title' => __('コンテンツ', 'ai-keiba-lab'),
			'links' => array(
				array('label' => __('トップページ', 'ai-keiba-lab'), 'url' => home_url('/')),
				array('label' => __('レース予想', 'ai-keiba-lab'), 'url' => get_post_type_archive_link('race_prediction') ?: home_url('/races/')),
				array('label' => __('AI競馬研究部一覧', 'ai-keiba-lab'), 'url' => get_post_type_archive_link('character') ?: home_url('/researchers/')),
				array('label' => __('最新データベース', 'ai-keiba-lab'), 'url' => get_permalink(get_option('page_for_posts')) ?: home_url('/columns/')),
			),
		),
		array(
			'title' => __('運営ポリシー', 'ai-keiba-lab'),
			'links' => array(
				array('label' => __('利用規約', 'ai-keiba-lab'), 'url' => '#'),
				array('label' => __('プライバシーポリシー', 'ai-keiba-lab'), 'url' => $privacy_id ? get_permalink($privacy_id) : home_url('/privacy-policy/')),
				array('label' => __('免責事項', 'ai-keiba-lab'), 'url' => '#'),
				array('label' => __('お問い合わせ', 'ai-keiba-lab'), 'url' => '#'),
			),
		),
	);
}

function aikl_social_links(): array {
	return array(
		array('label' => 'X', 'url' => '#'),
		array('label' => 'YT', 'url' => '#'),
		array('label' => 'IG', 'url' => '#'),
	);
}

function aikl_render_breadcrumbs(): void {
	$items = array(
		array(
			'label' => __('ホーム', 'ai-keiba-lab'),
			'url'   => home_url('/'),
		),
	);

	if (is_post_type_archive('race_prediction') || is_singular('race_prediction')) {
		$items[] = array(
			'label' => __('レース予想', 'ai-keiba-lab'),
			'url'   => get_post_type_archive_link('race_prediction'),
		);
	}

	if (is_post_type_archive('character') || is_singular('character')) {
		$items[] = array(
			'label' => __('AI競馬研究部一覧', 'ai-keiba-lab'),
			'url'   => get_post_type_archive_link('character'),
		);
	}

	if (is_home() || is_singular('post')) {
		$items[] = array(
			'label' => __('ブログ', 'ai-keiba-lab'),
			'url'   => get_permalink(get_option('page_for_posts')) ?: home_url('/columns/'),
		);
	}

	if (is_singular()) {
		$items[] = array(
			'label' => get_the_title(),
			'url'   => '',
		);
	}
	?>
	<nav class="breadcrumbs" aria-label="<?php esc_attr_e('Breadcrumb', 'ai-keiba-lab'); ?>">
		<ol class="breadcrumbs__list">
			<?php foreach ($items as $index => $item) : ?>
				<li class="breadcrumbs__item">
					<?php if (! empty($item['url']) && $index < count($items) - 1) : ?>
						<a href="<?php echo esc_url($item['url']); ?>"><?php echo esc_html($item['label']); ?></a>
					<?php else : ?>
						<span><?php echo esc_html($item['label']); ?></span>
					<?php endif; ?>
				</li>
			<?php endforeach; ?>
		</ol>
	</nav>
	<?php
}

function aikl_archive_heading(): array {
	if (is_post_type_archive('race_prediction')) {
		return array(
			'eyebrow' => __('AI RACE HUB', 'ai-keiba-lab'),
			'title'   => __('最新のレース予想と結果', 'ai-keiba-lab'),
			'body'    => __('公開中の予想と、結果確定後に同一ページで更新される情報をまとめて確認できます。', 'ai-keiba-lab'),
		);
	}

	if (is_post_type_archive('character')) {
		return array(
			'eyebrow' => __('AI RESEARCHERS', 'ai-keiba-lab'),
			'title'   => __('AI競馬研究部一覧', 'ai-keiba-lab'),
			'body'    => __('脚質、展開、血統、回収率まで、それぞれの強みを持つAI研究員のプロフィールです。', 'ai-keiba-lab'),
		);
	}

	return array(
		'eyebrow' => __('COLUMN', 'ai-keiba-lab'),
		'title'   => __('ブログ', 'ai-keiba-lab'),
		'body'    => __('予想の考え方、データ分析、競馬研究ログをまとめた読み物一覧です。', 'ai-keiba-lab'),
	);
}

function aikl_race_pick_mark_map(): array {
	return array(
		'本命' => array('mark' => '◎', 'tone' => 'primary', 'label' => '本命'),
		'対抗' => array('mark' => '○', 'tone' => 'blue', 'label' => '対抗'),
		'単穴' => array('mark' => '▲', 'tone' => 'gold', 'label' => '単穴'),
		'連下' => array('mark' => '△', 'tone' => 'lavender', 'label' => '連下'),
		'抑え' => array('mark' => '☆', 'tone' => 'rose', 'label' => '抑え'),
	);
}

function aikl_race_pick_display(string $label): array {
	$map = aikl_race_pick_mark_map();

	return $map[ $label ] ?? array(
		'mark'  => '・',
		'tone'  => 'neutral',
		'label' => $label ?: __('抑え', 'ai-keiba-lab'),
	);
}

function aikl_race_confidence_to_percent(string $value, int $index = 0): int {
	$clean = trim($value);

	if (preg_match('/(\d{2,3})/', $clean, $matches)) {
		return max(0, min(100, (int) $matches[1]));
	}

	$map = array(
		'S' => 89,
		'A' => 82,
		'B' => 76,
		'C' => 65,
		'D' => 58,
	);

	$key = strtoupper($clean);
	if (isset($map[ $key ])) {
		return $map[ $key ];
	}

	$fallbacks = array(88, 82, 76, 68, 58);

	return $fallbacks[ $index ] ?? 72;
}

function aikl_race_score_tone(int $score): string {
	if ($score >= 80) {
		return 'high';
	}

	if ($score >= 60) {
		return 'mid';
	}

	return 'low';
}

function aikl_race_archive_confidence_display(int $percent): array {
	if ($percent >= 85) {
		return array(
			'mark' => '★',
			'tone' => 'rose',
		);
	}

	if ($percent >= 80) {
		return array(
			'mark' => '◎',
			'tone' => 'primary',
		);
	}

	if ($percent >= 70) {
		return array(
			'mark' => '○',
			'tone' => 'blue',
		);
	}

	return array(
		'mark' => '▲',
		'tone' => 'gold',
	);
}

function aikl_race_parse_meta_assoc(int $post_id): array {
	$rows   = aikl_parse_pipe_rows(aikl_get_meta($post_id, 'race_meta_rows'));
	$parsed = array();

	foreach ($rows as $row) {
		if (count($row) < 2) {
			continue;
		}

		$parsed[ $row[0] ] = $row[1];
	}

	return $parsed;
}

function aikl_race_meta_value(int $post_id, array $labels, string $default = ''): string {
	$assoc = aikl_race_parse_meta_assoc($post_id);

	foreach ($labels as $label) {
		if (! empty($assoc[ $label ])) {
			return $assoc[ $label ];
		}
	}

	return $default;
}

function aikl_get_prediction_character_id(int $post_id): int {
	return (int) get_post_meta($post_id, '_aikl_linked_character_id', true);
}

function aikl_race_number_sort_value(string $race_number): int {
	if (preg_match('/\d+/', $race_number, $matches)) {
		return (int) $matches[0];
	}

	return PHP_INT_MAX;
}

function aikl_get_agent_characters(int $limit = 4): array {
	$characters = get_posts(
		array(
			'post_type'      => 'character',
			'post_status'    => 'publish',
			'posts_per_page' => $limit,
			'orderby'        => 'date',
			'order'          => 'ASC',
		)
	);

	$agents = array();

	foreach ($characters as $character) {
		$agents[] = array(
			'id'   => (int) $character->ID,
			'name' => get_the_title($character),
		);
	}

	while (count($agents) < $limit) {
		$agents[] = array(
			'id'   => 0,
			'name' => sprintf(__('AIエージェント%s', 'ai-keiba-lab'), chr(65 + count($agents))),
		);
	}

	return $agents;
}

function aikl_get_character_profile(int $character_id): array {
	if ($character_id <= 0) {
		return array();
	}

	$stats_rows = aikl_parse_pipe_rows(aikl_get_meta($character_id, 'stats'));
	$stats_map  = array();

	foreach ($stats_rows as $row) {
		if (count($row) >= 2) {
			$stats_map[ $row[0] ] = $row[1];
		}
	}

	return array(
		'id'             => $character_id,
		'name'           => get_the_title($character_id),
		'name_en'        => aikl_get_meta($character_id, 'role_en'),
		'role'           => aikl_get_meta($character_id, 'role_ja'),
		'specialty'      => aikl_get_meta($character_id, 'specialty'),
		'quote'          => aikl_get_meta($character_id, 'quote'),
		'intro'          => aikl_get_meta($character_id, 'profile_intro'),
		'hit_rate'       => $stats_map['的中率'] ?? '',
		'return_rate'    => $stats_map['回収率'] ?? '',
		'thumbnail_html' => get_the_post_thumbnail($character_id, 'thumbnail', array('class' => 'writer-card__avatar-image')),
	);
}

function aikl_character_stats_rows(int $character_id): array {
	if ($character_id <= 0) {
		return array();
	}

	return aikl_parse_pipe_rows(aikl_get_meta($character_id, 'stats'));
}

function aikl_character_metric_badges(int $character_id): array {
	$rows   = aikl_character_stats_rows($character_id);
	$badges = array();

	foreach ($rows as $row) {
		$label = $row[0] ?? '';
		$value = $row[1] ?? '';

		if ('' === $label || '' === $value) {
			continue;
		}

		if (false !== mb_strpos($label, '的中率')) {
			$badges[] = array(
				'label' => $label,
				'value' => $value,
				'tone'  => 'pink',
			);
		} elseif (false !== mb_strpos($label, '回収率')) {
			$badges[] = array(
				'label' => $label,
				'value' => $value,
				'tone'  => 'lavender',
			);
		}
	}

	if (empty($badges)) {
		$profile = aikl_get_character_profile($character_id);

		if ($profile['hit_rate']) {
			$badges[] = array(
				'label' => '的中率',
				'value' => $profile['hit_rate'],
				'tone'  => 'pink',
			);
		}

		if ($profile['return_rate']) {
			$badges[] = array(
				'label' => '回収率',
				'value' => $profile['return_rate'],
				'tone'  => 'lavender',
			);
		}
	}

	return array_slice($badges, 0, 2);
}

function aikl_character_detail_cards(int $character_id): array {
	$rows  = aikl_character_stats_rows($character_id);
	$cards = array();

	foreach ($rows as $row) {
		$label = $row[0] ?? '';
		$title = $row[1] ?? '';
		$body  = $row[2] ?? '';

		if ('' === $label || '' === $title) {
			continue;
		}

		if (false !== mb_strpos($label, '的中率') || false !== mb_strpos($label, '回収率')) {
			continue;
		}

		$cards[] = array(
			'label' => $label,
			'title' => $title,
			'body'  => $body,
		);
	}

	return array_slice($cards, 0, 4);
}

function aikl_character_parameter_bars(int $character_id): array {
	$cards      = aikl_character_detail_cards($character_id);
	$parameters = array();
	$fallbacks  = array(94, 87, 82, 76);

	foreach ($cards as $index => $card) {
		$body    = $card['body'] ?? '';
		$title   = $card['title'] ?? '';
		$percent = 0;

		if (preg_match('/(\d{1,3})\s*%/u', $title . ' ' . $body, $matches)) {
			$percent = max(0, min(100, (int) $matches[1]));
		}

		if ($percent <= 0) {
			$percent = $fallbacks[ $index ] ?? 72;
		}

		$parameters[] = array(
			'label'   => $card['label'],
			'percent' => $percent,
		);
	}

	return array_slice($parameters, 0, 4);
}

function aikl_post_primary_category(int $post_id): ?WP_Term {
	$terms = get_the_category($post_id);

	if (empty($terms) || is_wp_error($terms)) {
		return null;
	}

	return $terms[0];
}

function aikl_post_character_profile(int $post_id): array {
	$character_id = (int) get_post_meta($post_id, '_aikl_linked_character_id', true);

	if ($character_id > 0) {
		return aikl_get_character_profile($character_id);
	}

	return array(
		'id'             => 0,
		'name'           => get_bloginfo('name'),
		'name_en'        => '',
		'role'           => '',
		'specialty'      => '',
		'quote'          => '',
		'intro'          => get_bloginfo('description'),
		'hit_rate'       => '',
		'return_rate'    => '',
		'thumbnail_html' => '',
	);
}

function aikl_post_read_time(int $post_id): string {
	$content = wp_strip_all_tags(get_post_field('post_content', $post_id));
	$words   = preg_split('/\s+/u', trim($content));
	$count   = is_array($words) ? count(array_filter($words)) : 0;

	if ($count <= 0) {
		$count = mb_strlen(trim($content));
		$count = (int) ceil($count / 200);
	} else {
		$count = (int) ceil($count / 250);
	}

	return sprintf('約%d分', max(1, $count));
}

function aikl_related_posts(int $post_id, int $limit = 3): array {
	$category = aikl_post_primary_category($post_id);
	$args     = array(
		'post_type'      => 'post',
		'post_status'    => 'publish',
		'post__not_in'   => array($post_id),
		'posts_per_page' => $limit,
		'orderby'        => 'date',
		'order'          => 'DESC',
	);

	if ($category instanceof WP_Term) {
		$args['category__in'] = array($category->term_id);
	}

	$posts = get_posts($args);

	if (count($posts) < $limit) {
		$fallback = get_posts(
			array(
				'post_type'      => 'post',
				'post_status'    => 'publish',
				'post__not_in'   => array_merge(array($post_id), wp_list_pluck($posts, 'ID')),
				'posts_per_page' => $limit - count($posts),
				'orderby'        => 'date',
				'order'          => 'DESC',
			)
		);

		$posts = array_merge($posts, $fallback);
	}

	return $posts;
}

function aikl_race_basic_info_items(int $post_id): array {
	$surface         = aikl_get_meta($post_id, 'race_surface');
	$distance        = aikl_get_meta($post_id, 'race_distance');
	$condition       = trim($surface . ' ' . $distance);
	$is_finalized    = aikl_race_is_finalized($post_id);
	$weather         = aikl_get_race_scalar_meta($post_id, 'race_weather', '', 'race_weather_track');
	$track_condition = aikl_get_race_scalar_meta($post_id, 'race_track_condition', '', 'race_weather_track');
	$weather_value   = $is_finalized ? trim($weather . '・' . $track_condition, '・') : ($track_condition ?: $weather);
	$weather_label   = $is_finalized ? '天候/馬場' : '馬場状態';

	return array(
		array('label' => '開催日', 'value' => aikl_get_race_scalar_meta($post_id, 'race_date')),
		array('label' => '競馬場', 'value' => aikl_get_race_scalar_meta($post_id, 'race_venue')),
		array('label' => 'レース番号', 'value' => aikl_get_race_scalar_meta($post_id, 'race_number')),
		array('label' => 'レース名', 'value' => get_the_title($post_id)),
		array('label' => '発走時刻', 'value' => aikl_get_race_scalar_meta($post_id, 'race_post_time', aikl_race_meta_value($post_id, array('発走時刻', '発走')))),
		array('label' => '距離', 'value' => $condition),
		array('label' => $weather_label, 'value' => $weather_value ?: aikl_race_meta_value($post_id, array('天候/馬場', '馬場状態', '馬場'), $is_finalized ? '晴・良' : '良')),
		array('label' => '出走頭数', 'value' => aikl_get_race_scalar_meta($post_id, 'race_runner_count', aikl_race_meta_value($post_id, array('出走頭数', '頭数')))),
		array('label' => '予想ペース', 'value' => aikl_get_race_scalar_meta($post_id, 'race_pace', aikl_race_meta_value($post_id, array('予想ペース', 'ペース')))),
	);
}

function aikl_race_pick_entries(int $post_id): array {
	$json    = aikl_get_json_meta($post_id, 'race_picks_json');
	$entries = array();

	if ($json) {
		foreach ($json as $index => $row) {
			$type       = (string) ($row['label'] ?? $row['type'] ?? '');
			$mark       = (string) ($row['mark'] ?? '');
			$tone       = aikl_race_pick_display($type)['tone'];
			$horse      = trim((string) ($row['horse_number'] ?? '') . ' ' . (string) ($row['horse_name'] ?? ''));
			$note       = (string) ($row['comment'] ?? '');
			$confidence = (string) ($row['confidence_percent'] ?? '');
			$score_map  = is_array($row['scores'] ?? null) ? $row['scores'] : array();
			$scores     = array(
				(int) ($score_map['total'] ?? 0),
				(int) ($score_map['index'] ?? 0),
				(int) ($score_map['bloodline'] ?? $score_map['axis'] ?? 0),
				(int) ($score_map['pace'] ?? 0),
				(int) ($score_map['training'] ?? $score_map['value'] ?? 0),
			);

			if (! $mark || ! $type) {
				$display = aikl_race_pick_display($type);
			} else {
				$display = array(
					'mark'  => $mark,
					'tone'  => $tone,
					'label' => $type,
				);
			}

			if (! array_filter($scores)) {
				$base   = aikl_race_confidence_to_percent($confidence, $index);
				$scores = array(
					$base,
					max(45, $base - 6),
					max(42, $base - 14 + ($index * 2)),
					max(48, $base - 10 + (($index % 2) * 6)),
					max(40, $base - 4 + ($index * 3)),
				);
			}

			$entries[] = array(
				'type'       => $type,
				'mark'       => $display['mark'],
				'tone'       => $display['tone'],
				'label'      => $display['label'],
				'horse'      => trim($horse),
				'note'       => $note,
				'confidence' => $confidence,
				'percent'    => aikl_race_confidence_to_percent($confidence, $index),
				'scores'     => array_map('intval', $scores),
			);
		}

		return $entries;
	}

	$rows = aikl_parse_pipe_rows(aikl_get_meta($post_id, 'race_picks'));

	foreach ($rows as $index => $row) {
		$type       = $row[0] ?? '';
		$horse      = $row[1] ?? '';
		$note       = $row[2] ?? '';
		$confidence = $row[3] ?? '';
		$scores     = array_slice($row, 4, 5);
		$display    = aikl_race_pick_display($type);

		if (count($scores) < 5) {
			$base   = aikl_race_confidence_to_percent($confidence, $index);
			$scores = array(
				$base,
				max(45, $base - 6),
				max(42, $base - 14 + ($index * 2)),
				max(48, $base - 10 + (($index % 2) * 6)),
				max(40, $base - 4 + ($index * 3)),
			);
		}

		$entries[] = array(
			'type'       => $type,
			'mark'       => $display['mark'],
			'tone'       => $display['tone'],
			'label'      => $display['label'],
			'horse'      => $horse,
			'note'       => $note,
			'confidence' => $confidence,
			'percent'    => aikl_race_confidence_to_percent($confidence, $index),
			'scores'     => array_map('intval', $scores),
		);
	}

	return $entries;
}

function aikl_race_entry_table_entries(int $post_id): array {
	$json    = aikl_get_json_meta($post_id, 'race_entries_json');
	$entries = array();

	if ($json) {
		foreach ($json as $index => $row) {
			if (! is_array($row)) {
				continue;
			}

			$scores = is_array($row['scores'] ?? null) ? $row['scores'] : array();
			$breakdown_scores = aikl_race_entry_score_breakdown_map($row['score_breakdown'] ?? array());
			$past   = $row['past_performances'] ?? $row['past_runs'] ?? array();

			$entries[] = array(
				'mark'          => aikl_array_first_string($row, array('mark', 'symbol', 'prediction_mark', 'ai_mark'), '−'),
				'frame_number'  => aikl_array_first_string($row, array('frame_number', 'frame_no', 'bracket_number', 'waku')),
				'horse_number'  => aikl_array_first_string($row, array('horse_number', 'horse_no', 'number', 'num', 'umaban')),
				'horse_name'    => aikl_array_first_string($row, array('horse_name', 'name')),
				'jockey_name'   => aikl_array_first_string($row, array('jockey_name', 'jockey')),
				'scores'        => array(
					'total'     => aikl_array_first_int($scores, array('total', 'overall'), aikl_array_first_int($row, array('total_score', 'score'), 0)),
					'index'     => aikl_array_first_int($scores, array('index', 'time_index'), aikl_array_first_int($breakdown_scores, array('index'), aikl_array_first_int($row, array('index_score', 'speed'), 0))),
					'bloodline' => aikl_array_first_int($scores, array('bloodline', 'pedigree', 'axis'), aikl_array_first_int($breakdown_scores, array('bloodline'), aikl_array_first_int($row, array('bloodline_score', 'pedigree_score', 'suitability'), 0))),
					'pace'      => aikl_array_first_int($scores, array('pace'), aikl_array_first_int($breakdown_scores, array('pace'), aikl_array_first_int($row, array('pace_score', 'spurt'), 0))),
					'training'  => aikl_array_first_int($scores, array('training', 'workout', 'value'), aikl_array_first_int($breakdown_scores, array('training'), aikl_array_first_int($row, array('training_score', 'workout_score'), 0))),
				),
				'past_runs'     => aikl_normalize_race_entry_past_runs(is_array($past) ? $past : array()),
				'sort'          => aikl_array_first_int($row, array('sort'), $index + 1),
			);
		}

		usort(
			$entries,
			static function (array $a, array $b): int {
				$a_number = (int) ($a['horse_number'] ?: 999);
				$b_number = (int) ($b['horse_number'] ?: 999);

				return ($a_number <=> $b_number) ?: ((int) $a['sort'] <=> (int) $b['sort']);
			}
		);

		return $entries;
	}

	foreach (aikl_race_pick_entries($post_id) as $index => $pick) {
		$horse_number = '';
		$horse_name   = trim((string) ($pick['horse'] ?? ''));

		if (preg_match('/^(\d+)\s*(.+)$/u', $horse_name, $matches)) {
			$horse_number = $matches[1];
			$horse_name   = trim($matches[2]);
		}

		$pick_scores = array_values($pick['scores'] ?? array());
		$entries[]   = array(
			'mark'          => (string) ($pick['mark'] ?? '−'),
			'frame_number'  => '',
			'horse_number'  => $horse_number,
			'horse_name'    => $horse_name,
			'jockey_name'   => '',
			'scores'        => array(
				'total'     => (int) ($pick_scores[0] ?? $pick['percent'] ?? 0),
				'index'     => (int) ($pick_scores[1] ?? 0),
				'bloodline' => (int) ($pick_scores[2] ?? 0),
				'pace'      => (int) ($pick_scores[3] ?? 0),
				'training'  => (int) ($pick_scores[4] ?? 0),
			),
			'past_runs'     => array(),
			'sort'          => $index + 1,
		);
	}

	return $entries;
}

function aikl_normalize_race_entry_past_runs(array $rows): array {
	$runs = array();

	foreach (array_slice($rows, 0, 5) as $row) {
		if (! is_array($row)) {
			continue;
		}

		$surface  = aikl_array_first_string($row, array('surface', 'track_type'));
		$distance = aikl_array_first_string($row, array('distance'));
		$condition = aikl_array_first_string($row, array('condition', 'track_condition', 'going'));
		$detail   = trim($surface . $distance . ' ' . $condition);

		$runs[] = array(
			'date'      => aikl_array_first_string($row, array('date', 'race_date')),
			'rating'    => aikl_array_first_string($row, array('rating', 'grade', 'class')),
			'venue'     => aikl_array_first_string($row, array('venue', 'course')),
			'detail'    => '' !== $detail ? $detail : aikl_array_first_string($row, array('detail', 'condition_text')),
			'place'     => aikl_array_first_string($row, array('place', 'finish', 'finish_position')),
			'margin'    => str_replace('秒', '', aikl_array_first_string($row, array('margin', 'difference', 'time_diff'))),
			'score'     => aikl_array_first_string($row, array('score', 'index', 'time_index_score')),
		);
	}

	return $runs;
}

function aikl_race_entry_score_breakdown_map($value): array {
	if (! is_array($value)) {
		return array();
	}

	$agent_key_map = array(
		'index_agent_v0'     => 'index',
		'pace_agent_v0'      => 'pace',
		'pedigree_agent_v0'  => 'bloodline',
		'condition_agent_v0' => 'bloodline',
		'workout_agent_v0'   => 'training',
	);
	$result        = array();

	foreach ($value as $item) {
		if (! is_array($item)) {
			continue;
		}

		$agent_id = (string) ($item['agent_id'] ?? '');
		$key      = $agent_key_map[ $agent_id ] ?? '';

		if ('bloodline' === $key && 'pedigree_agent_v0' === $agent_id && isset($item['score']) && is_numeric($item['score'])) {
			$result[ $key ] = (int) round((float) $item['score']);
		} elseif ('' !== $key && ! isset($result[ $key ]) && isset($item['score']) && is_numeric($item['score'])) {
			$result[ $key ] = (int) round((float) $item['score']);
		}
	}

	return $result;
}

function aikl_array_first_string(array $row, array $keys, string $default = ''): string {
	foreach ($keys as $key) {
		if (isset($row[ $key ]) && '' !== trim((string) $row[ $key ])) {
			return trim((string) $row[ $key ]);
		}
	}

	return $default;
}

function aikl_array_first_int(array $row, array $keys, int $default = 0): int {
	foreach ($keys as $key) {
		if (isset($row[ $key ]) && is_numeric($row[ $key ])) {
			return (int) $row[ $key ];
		}
	}

	return $default;
}

function aikl_race_results_entries(int $post_id): array {
	$json    = aikl_get_json_meta($post_id, 'race_results_json');
	$entries = array();

	if ($json) {
		foreach ($json as $row) {
			$entries[] = array(
				'place'   => isset($row['place']) ? (string) $row['place'] . '着' : '',
				'number'  => (string) ($row['horse_number'] ?? ''),
				'horse'   => (string) ($row['horse_name'] ?? ''),
				'popular' => isset($row['popular']) && '' !== (string) $row['popular'] ? (string) $row['popular'] . '人気' : '',
				'odds'    => isset($row['odds']) && '' !== (string) $row['odds'] ? (string) $row['odds'] . '倍' : '',
				'mark'    => (string) ($row['mark'] ?? ''),
			);
		}

		return $entries;
	}

	$rows = aikl_parse_pipe_rows(aikl_get_meta($post_id, 'race_results'));

	foreach ($rows as $index => $row) {
		$legacy_popular = '';
		$legacy_odds    = '';

		if (isset($row[2]) && false !== strpos($row[2], '/')) {
			$parts          = array_map('trim', explode('/', $row[2], 2));
			$legacy_popular = $parts[0] ?? '';
			$legacy_odds    = $parts[1] ?? '';
		}

		$entries[] = array(
			'place'   => $row[0] ?? '',
			'number'  => isset($row[5]) ? ($row[1] ?? '') : '',
			'horse'   => isset($row[5]) ? ($row[2] ?? '') : ($row[1] ?? ''),
			'popular' => isset($row[5]) ? ($row[3] ?? '') : $legacy_popular,
			'odds'    => isset($row[5]) ? ($row[4] ?? '') : $legacy_odds,
			'mark'    => isset($row[5]) ? ($row[5] ?? '') : (aikl_race_pick_display(aikl_race_pick_entries($post_id)[ $index ]['type'] ?? '')['mark']),
		);
	}

	return $entries;
}

function aikl_race_bet_entries(int $post_id): array {
	$json    = aikl_get_json_meta($post_id, 'race_bets_json');
	$entries = array();

	if ($json) {
		foreach ($json as $row) {
			$entries[] = array(
				'type'    => (string) ($row['type_label'] ?? $row['type'] ?? ''),
				'ticket'  => (string) ($row['ticket'] ?? ''),
				'stake'   => isset($row['stake']) && '' !== (string) $row['stake'] ? number_format_i18n((int) $row['stake']) . '円' : '',
				'result'  => (string) ($row['result_label'] ?? $row['result'] ?? ''),
				'payout'  => isset($row['payout']) && '' !== (string) $row['payout'] ? number_format_i18n((int) $row['payout']) . '円' : '',
				'comment' => (string) ($row['comment'] ?? ''),
			);
		}

		return $entries;
	}

	$rows = aikl_parse_pipe_rows(aikl_get_meta($post_id, 'race_bets'));

	foreach ($rows as $row) {
		$entries[] = array(
			'type'    => $row[0] ?? '',
			'ticket'  => $row[1] ?? '',
			'stake'   => $row[2] ?? '',
			'result'  => $row[3] ?? '',
			'payout'  => $row[4] ?? '',
			'comment' => $row[5] ?? '',
		);
	}

	return $entries;
}

function aikl_race_is_finalized(int $post_id): bool {
	$status       = aikl_get_meta($post_id, 'race_status', '');
	$status_label = aikl_get_meta($post_id, 'race_status_label');

	if ('finalized' === $status) {
		return true;
	}

	return false !== mb_strpos($status_label, '結果') || ! empty(aikl_race_results_entries($post_id));
}

function aikl_race_find_result_for_horse(int $post_id, string $horse): string {
	if ('' === $horse) {
		return '';
	}

	$needle = preg_replace('/^\d+\s+/u', '', $horse);

	foreach (aikl_race_results_entries($post_id) as $result) {
		$result_horse = $result['horse'] ?? '';

		if ($needle === $result_horse || false !== mb_strpos($result_horse, $needle)) {
			$parts = array_filter(
				array(
					$result['place'] ?? '',
					$result['popular'] ?? '',
					$result['odds'] ?? '',
				)
			);

			return implode(' / ', $parts);
		}
	}

	return '';
}

function aikl_format_race_tab_date(string $date): string {
	$timestamp = strtotime($date);

	if (! $timestamp) {
		return $date;
	}

	$weekdays = array('日', '月', '火', '水', '木', '金', '土');

	return wp_date('n/j', $timestamp) . '(' . $weekdays[ (int) wp_date('w', $timestamp) ] . ')';
}

function aikl_race_venue_english(string $venue): string {
	$map = array(
		'東京'   => 'Tokyo',
		'中山'   => 'Nakayama',
		'京都'   => 'Kyoto',
		'阪神'   => 'Hanshin',
		'小倉'   => 'Kokura',
		'札幌'   => 'Sapporo',
		'函館'   => 'Hakodate',
		'新潟'   => 'Niigata',
		'福島'   => 'Fukushima',
		'中京'   => 'Chukyo',
	);

	foreach ($map as $keyword => $english) {
		if (false !== mb_strpos($venue, $keyword)) {
			return $english;
		}
	}

	return $venue;
}

function aikl_race_archive_filters(): array {
	$posts = get_posts(
		array(
			'post_type'      => 'race_prediction',
			'posts_per_page' => -1,
			'post_status'    => 'publish',
			'fields'         => 'ids',
		)
	);

	$dates  = array();
	$venues = array();

	foreach ($posts as $post_id) {
		$date  = aikl_get_meta($post_id, 'race_date');
		$venue = aikl_get_meta($post_id, 'race_venue');

		if ($date && ! in_array($date, $dates, true)) {
			$dates[] = $date;
		}

		if ($date && $venue) {
			if (! isset($venues[ $date ])) {
				$venues[ $date ] = array();
			}

			if (! in_array($venue, $venues[ $date ], true)) {
				$venues[ $date ][] = $venue;
			}
		}
	}

	usort(
		$dates,
		static function (string $left, string $right): int {
			return strcmp($right, $left);
		}
	);

	$today = current_time('Y-m-d');
	$default_selected_date = '';

	foreach (array_reverse($dates) as $date) {
		if ($date >= $today) {
			$default_selected_date = $date;
			break;
		}
	}

	if (! $default_selected_date) {
		$default_selected_date = $dates[0] ?? '';
	}

	$selected_date = isset($_GET['date']) ? sanitize_text_field(wp_unslash($_GET['date'])) : $default_selected_date;
	if (! in_array($selected_date, $dates, true)) {
		$selected_date = $default_selected_date;
	}

	$selected_venue = isset($_GET['venue']) ? sanitize_text_field(wp_unslash($_GET['venue'])) : ($venues[ $selected_date ][0] ?? '');
	if (! in_array($selected_venue, $venues[ $selected_date ] ?? array(), true)) {
		$selected_venue = $venues[ $selected_date ][0] ?? '';
	}

	return array(
		'dates'          => $dates,
		'venues_by_date' => $venues,
		'selected_date'  => $selected_date,
		'selected_venue' => $selected_venue,
	);
}
