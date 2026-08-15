<?php
/**
 * Admin meta boxes for theme content.
 *
 * @package AI_Keiba_Lab
 */

function aikl_register_race_prediction_meta(): void {
	$fields = array(
		'linked_character_id'       => array('type' => 'integer', 'default' => 0),
		'race_date'                 => array('type' => 'string', 'default' => ''),
		'race_grade'                => array('type' => 'string', 'default' => ''),
		'race_venue'                => array('type' => 'string', 'default' => ''),
		'race_number'               => array('type' => 'string', 'default' => ''),
		'race_surface'              => array('type' => 'string', 'default' => ''),
		'race_distance'             => array('type' => 'string', 'default' => ''),
		'race_post_time'            => array('type' => 'string', 'default' => ''),
		'race_weather'              => array('type' => 'string', 'default' => ''),
		'race_track_condition'      => array('type' => 'string', 'default' => ''),
		'race_runner_count'         => array('type' => 'integer', 'default' => 0),
		'race_pace'                 => array('type' => 'string', 'default' => ''),
		'race_status'               => array('type' => 'string', 'default' => 'published'),
		'race_status_label'         => array('type' => 'string', 'default' => ''),
		'race_update_time'          => array('type' => 'string', 'default' => ''),
		'race_notice'               => array('type' => 'string', 'default' => ''),
		'race_confidence_summary'   => array('type' => 'string', 'default' => ''),
		'race_confidence_score'     => array('type' => 'integer', 'default' => 0),
		'race_commentary'           => array('type' => 'string', 'default' => ''),
		'race_review'               => array('type' => 'string', 'default' => ''),
		'race_conclusion'           => array('type' => 'string', 'default' => ''),
		'race_picks_json'           => array('type' => 'string', 'default' => '[]'),
		'race_entries_json'         => array('type' => 'string', 'default' => '[]'),
		'race_results_json'         => array('type' => 'string', 'default' => '[]'),
		'race_bets_json'            => array('type' => 'string', 'default' => '[]'),
	);

	foreach ($fields as $field => $config) {
		register_post_meta(
			'race_prediction',
			'_aikl_' . $field,
			array(
				'single'            => true,
				'type'              => $config['type'],
				'default'           => $config['default'],
				'show_in_rest'      => true,
				'auth_callback'     => static function (): bool {
					return current_user_can('edit_posts');
				},
				'sanitize_callback' => null,
			)
		);
	}
}
add_action('init', 'aikl_register_race_prediction_meta', 20);

function aikl_register_meta_boxes(): void {
	add_meta_box(
		'aikl_race_fields',
		__('Race Details', 'ai-keiba-lab'),
		'aikl_render_race_meta_box',
		'race_prediction',
		'normal',
		'high'
	);

	add_meta_box(
		'aikl_character_fields',
		__('Character Details', 'ai-keiba-lab'),
		'aikl_render_character_meta_box',
		'character',
		'normal',
		'high'
	);
}
add_action('add_meta_boxes', 'aikl_register_meta_boxes');

function aikl_render_race_meta_box(WP_Post $post): void {
	wp_nonce_field('aikl_save_race_meta', 'aikl_race_nonce');

	$fields = array(
		'linked_character_id'       => '',
		'race_date'                 => '',
		'race_grade'                => '',
		'race_venue'                => '',
		'race_number'               => '',
		'race_surface'              => '',
		'race_distance'             => '',
		'race_post_time'            => '',
		'race_weather'              => '',
		'race_track_condition'      => '',
		'race_runner_count'         => '',
		'race_pace'                 => '',
		'race_status'               => 'published',
		'race_status_label'         => '',
		'race_notice'               => '',
		'race_update_time'          => '',
		'race_confidence_summary'   => '',
		'race_confidence_score'     => '',
		'race_picks_json'           => '[]',
		'race_entries_json'         => '[]',
		'race_results_json'         => '[]',
		'race_bets_json'            => '[]',
		'race_commentary'           => '',
		'race_review'               => '',
		'race_conclusion'           => '',
	);

	foreach ($fields as $key => $default) {
		$value          = get_post_meta($post->ID, '_aikl_' . $key, true);
		$fields[ $key ] = '' !== (string) $value ? $value : $default;
	}

	if ('' === (string) $fields['race_weather']) {
		$legacy_weather_track = (string) get_post_meta($post->ID, '_aikl_race_weather_track', true);

		if ('' !== trim($legacy_weather_track)) {
			$parts                          = preg_split('/[\/・]/u', $legacy_weather_track);
			$fields['race_weather']         = trim((string) ($parts[0] ?? ''));
			$fields['race_track_condition'] = trim((string) ($parts[1] ?? ''));
		}
	}

	if ('[]' === (string) $fields['race_picks_json'] || '' === trim((string) $fields['race_picks_json'])) {
		$fields['race_picks_json'] = wp_json_encode(aikl_convert_legacy_race_picks_to_json($post->ID), JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT);
	}

	if ('[]' === (string) $fields['race_results_json'] || '' === trim((string) $fields['race_results_json'])) {
		$fields['race_results_json'] = wp_json_encode(aikl_convert_legacy_race_results_to_json($post->ID), JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT);
	}

	if ('[]' === (string) $fields['race_bets_json'] || '' === trim((string) $fields['race_bets_json'])) {
		$fields['race_bets_json'] = wp_json_encode(aikl_convert_legacy_race_bets_to_json($post->ID), JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT);
	}

	if ('' === (string) $fields['race_confidence_summary']) {
		$fields['race_confidence_summary'] = (string) get_post_meta($post->ID, '_aikl_race_confidence', true);
	}

	$characters = get_posts(
		array(
			'post_type'      => 'character',
			'post_status'    => 'publish',
			'posts_per_page' => -1,
			'orderby'        => 'date',
			'order'          => 'ASC',
		)
	);
	?>
	<p>
		<label for="aikl_linked_character_id"><?php esc_html_e('Linked Writer', 'ai-keiba-lab'); ?></label><br>
		<select class="widefat" id="aikl_linked_character_id" name="aikl_linked_character_id">
			<option value=""><?php esc_html_e('Select writer', 'ai-keiba-lab'); ?></option>
			<?php foreach ($characters as $character) : ?>
				<option value="<?php echo esc_attr((string) $character->ID); ?>" <?php selected((string) $fields['linked_character_id'], (string) $character->ID); ?>>
					<?php echo esc_html(get_the_title($character)); ?>
				</option>
			<?php endforeach; ?>
		</select>
	</p>
	<p><label for="aikl_race_date"><?php esc_html_e('Race Date', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="date" id="aikl_race_date" name="aikl_race_date" value="<?php echo esc_attr((string) $fields['race_date']); ?>"></p>
	<p><label for="aikl_race_grade"><?php esc_html_e('Grade', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_grade" name="aikl_race_grade" value="<?php echo esc_attr((string) $fields['race_grade']); ?>" placeholder="G1 / G2 / G3"></p>
	<p><label for="aikl_race_venue"><?php esc_html_e('Venue', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_venue" name="aikl_race_venue" value="<?php echo esc_attr((string) $fields['race_venue']); ?>" placeholder="東京 / 阪神 / 中京"></p>
	<p><label for="aikl_race_number"><?php esc_html_e('Race Number', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_number" name="aikl_race_number" value="<?php echo esc_attr((string) $fields['race_number']); ?>" placeholder="11R"></p>
	<p><label for="aikl_race_surface"><?php esc_html_e('Surface', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_surface" name="aikl_race_surface" value="<?php echo esc_attr((string) $fields['race_surface']); ?>" placeholder="芝 / ダート"></p>
	<p><label for="aikl_race_distance"><?php esc_html_e('Distance', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_distance" name="aikl_race_distance" value="<?php echo esc_attr((string) $fields['race_distance']); ?>" placeholder="1800m"></p>
	<p><label for="aikl_race_post_time"><?php esc_html_e('Post Time', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_post_time" name="aikl_race_post_time" value="<?php echo esc_attr((string) $fields['race_post_time']); ?>" placeholder="15:30"></p>
	<p><label for="aikl_race_weather"><?php esc_html_e('Weather', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_weather" name="aikl_race_weather" value="<?php echo esc_attr((string) $fields['race_weather']); ?>" placeholder="晴 / 曇 / 雨"></p>
	<p><label for="aikl_race_track_condition"><?php esc_html_e('Track Condition', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_track_condition" name="aikl_race_track_condition" value="<?php echo esc_attr((string) $fields['race_track_condition']); ?>" placeholder="良 / 稍重 / 重 / 不良"></p>
	<p><label for="aikl_race_runner_count"><?php esc_html_e('Runner Count', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="number" min="0" id="aikl_race_runner_count" name="aikl_race_runner_count" value="<?php echo esc_attr((string) $fields['race_runner_count']); ?>" placeholder="16"></p>
	<p><label for="aikl_race_pace"><?php esc_html_e('Expected Pace', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_pace" name="aikl_race_pace" value="<?php echo esc_attr((string) $fields['race_pace']); ?>" placeholder="ハイペース"></p>
	<p>
		<label for="aikl_race_status"><?php esc_html_e('Status Code', 'ai-keiba-lab'); ?></label><br>
		<select class="widefat" id="aikl_race_status" name="aikl_race_status">
			<option value="scheduled" <?php selected((string) $fields['race_status'], 'scheduled'); ?>><?php esc_html_e('scheduled', 'ai-keiba-lab'); ?></option>
			<option value="published" <?php selected((string) $fields['race_status'], 'published'); ?>><?php esc_html_e('published', 'ai-keiba-lab'); ?></option>
			<option value="finalized" <?php selected((string) $fields['race_status'], 'finalized'); ?>><?php esc_html_e('finalized', 'ai-keiba-lab'); ?></option>
		</select>
	</p>
	<p><label for="aikl_race_status_label"><?php esc_html_e('Status Label', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_status_label" name="aikl_race_status_label" value="<?php echo esc_attr((string) $fields['race_status_label']); ?>" placeholder="予想公開中 / 結果確定"></p>
	<p><label for="aikl_race_notice"><?php esc_html_e('Notice Banner', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="3" id="aikl_race_notice" name="aikl_race_notice" placeholder="更新情報や結果確定メッセージ"><?php echo esc_textarea((string) $fields['race_notice']); ?></textarea></p>
	<p><label for="aikl_race_update_time"><?php esc_html_e('Archive Update Time', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_race_update_time" name="aikl_race_update_time" value="<?php echo esc_attr((string) $fields['race_update_time']); ?>" placeholder="2026-07-23 08:45"></p>
	<p><label for="aikl_race_confidence_summary"><?php esc_html_e('Confidence Summary', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="4" id="aikl_race_confidence_summary" name="aikl_race_confidence_summary" placeholder="予想の根拠や自信度の説明"><?php echo esc_textarea((string) $fields['race_confidence_summary']); ?></textarea></p>
	<p><label for="aikl_race_confidence_score"><?php esc_html_e('Confidence Score (%)', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="number" min="0" max="100" id="aikl_race_confidence_score" name="aikl_race_confidence_score" value="<?php echo esc_attr((string) $fields['race_confidence_score']); ?>" placeholder="75"></p>
	<p><label for="aikl_race_picks_json"><?php esc_html_e('Race Picks JSON', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="12" id="aikl_race_picks_json" name="aikl_race_picks_json" placeholder='[{"sort":1,"type":"honmei","label":"本命","mark":"◎","horse_number":"3","horse_name":"サンプルホース","comment":"末脚の安定感を評価","confidence_code":"high","confidence_percent":82,"scores":{"total":82,"index":75,"bloodline":68,"pace":88,"training":70}}]'><?php echo esc_textarea((string) $fields['race_picks_json']); ?></textarea></p>
	<p><label for="aikl_race_results_json"><?php esc_html_e('Race Results JSON', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="10" id="aikl_race_results_json" name="aikl_race_results_json" placeholder='[{"place":1,"horse_number":"3","horse_name":"サンプルホース","popular":1,"odds":2.8,"mark":"◎"}]'><?php echo esc_textarea((string) $fields['race_results_json']); ?></textarea></p>
	<p><label for="aikl_race_bets_json"><?php esc_html_e('Betting JSON', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="10" id="aikl_race_bets_json" name="aikl_race_bets_json" placeholder='[{"sort":1,"type":"win","type_label":"単勝","ticket":"3","stake":1000,"result":"hit","result_label":"的中","payout":2800,"comment":"本命を信頼"}]'><?php echo esc_textarea((string) $fields['race_bets_json']); ?></textarea></p>
	<p><label for="aikl_race_commentary"><?php esc_html_e('Memo / One Comment', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="4" id="aikl_race_commentary" name="aikl_race_commentary" placeholder="短めのひとことコメント"><?php echo esc_textarea((string) $fields['race_commentary']); ?></textarea></p>
	<p><label for="aikl_race_review"><?php esc_html_e('Race Highlights', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="5" id="aikl_race_review" name="aikl_race_review" placeholder="見どころ、もしくは振り返り"><?php echo esc_textarea((string) $fields['race_review']); ?></textarea></p>
	<p><label for="aikl_race_conclusion"><?php esc_html_e('Conclusion', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="5" id="aikl_race_conclusion" name="aikl_race_conclusion" placeholder="予想の結論、または結果の総括"><?php echo esc_textarea((string) $fields['race_conclusion']); ?></textarea></p>
	<p><label for="aikl_race_entries_json"><?php esc_html_e('Race Entries JSON', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="12" id="aikl_race_entries_json" name="aikl_race_entries_json" placeholder='[{"waku":1,"num":1,"symbol":"◎","name":"サンプルホース","jockey":"武豊","score":82,"speed":75,"spurt":88,"suitability":68}]'><?php echo esc_textarea((string) $fields['race_entries_json']); ?></textarea></p>
	<?php
}

function aikl_render_character_meta_box(WP_Post $post): void {
	wp_nonce_field('aikl_save_character_meta', 'aikl_character_nonce');

	$fields = array(
		'role_ja'           => '',
		'role_en'           => '',
		'researcher_number' => '',
		'quote'             => '',
		'specialty'         => '',
		'profile_intro'     => '',
		'stats'             => '',
	);

	foreach ($fields as $key => $default) {
		$fields[ $key ] = get_post_meta($post->ID, '_aikl_' . $key, true) ?: $default;
	}
	?>
	<p><label for="aikl_role_ja"><?php esc_html_e('Role (JA)', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_role_ja" name="aikl_role_ja" value="<?php echo esc_attr($fields['role_ja']); ?>"></p>
	<p><label for="aikl_role_en"><?php esc_html_e('Role (EN)', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_role_en" name="aikl_role_en" value="<?php echo esc_attr($fields['role_en']); ?>"></p>
	<p><label for="aikl_researcher_number"><?php esc_html_e('Researcher Number', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_researcher_number" name="aikl_researcher_number" value="<?php echo esc_attr($fields['researcher_number']); ?>" placeholder="01"></p>
	<p><label for="aikl_specialty"><?php esc_html_e('Specialty', 'ai-keiba-lab'); ?></label><br><input class="widefat" type="text" id="aikl_specialty" name="aikl_specialty" value="<?php echo esc_attr($fields['specialty']); ?>"></p>
	<p><label for="aikl_quote"><?php esc_html_e('Quote', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="3" id="aikl_quote" name="aikl_quote"><?php echo esc_textarea($fields['quote']); ?></textarea></p>
	<p><label for="aikl_profile_intro"><?php esc_html_e('Profile Intro', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="4" id="aikl_profile_intro" name="aikl_profile_intro"><?php echo esc_textarea($fields['profile_intro']); ?></textarea></p>
	<p><label for="aikl_stats"><?php esc_html_e('Stats / Specs', 'ai-keiba-lab'); ?></label><br><textarea class="widefat" rows="8" id="aikl_stats" name="aikl_stats" placeholder="的中率|72%&#10;回収率|134%"><?php echo esc_textarea($fields['stats']); ?></textarea></p>
	<?php
}

function aikl_save_post_meta(int $post_id): void {
	if (defined('DOING_AUTOSAVE') && DOING_AUTOSAVE) {
		return;
	}

	if (isset($_POST['aikl_race_nonce']) && wp_verify_nonce(sanitize_text_field(wp_unslash($_POST['aikl_race_nonce'])), 'aikl_save_race_meta')) {
		$race_fields = array(
			'linked_character_id',
			'race_date',
			'race_grade',
			'race_venue',
			'race_number',
			'race_surface',
			'race_distance',
			'race_post_time',
			'race_weather',
			'race_track_condition',
			'race_runner_count',
			'race_pace',
			'race_status',
			'race_status_label',
			'race_notice',
			'race_update_time',
			'race_confidence_summary',
			'race_confidence_score',
			'race_picks_json',
			'race_entries_json',
			'race_results_json',
			'race_bets_json',
			'race_commentary',
			'race_review',
			'race_conclusion',
		);

		foreach ($race_fields as $field) {
			if ('race_entries_json' === $field && ! isset($_POST['aikl_race_entries_json'])) {
				continue;
			}

			$value = isset($_POST[ 'aikl_' . $field ]) ? wp_unslash($_POST[ 'aikl_' . $field ]) : '';

			if ('linked_character_id' === $field) {
				update_post_meta($post_id, '_aikl_' . $field, absint($value));
				continue;
			}

			if (in_array($field, array('race_runner_count', 'race_confidence_score'), true)) {
				update_post_meta($post_id, '_aikl_' . $field, max(0, absint($value)));
				continue;
			}

			if (in_array($field, array('race_picks_json', 'race_entries_json', 'race_results_json', 'race_bets_json'), true)) {
				update_post_meta($post_id, '_aikl_' . $field, aikl_sanitize_json_meta_string((string) $value));
				continue;
			}

			update_post_meta($post_id, '_aikl_' . $field, sanitize_textarea_field((string) $value));
		}
	}

	if (isset($_POST['aikl_character_nonce']) && wp_verify_nonce(sanitize_text_field(wp_unslash($_POST['aikl_character_nonce'])), 'aikl_save_character_meta')) {
		$character_fields = array(
			'role_ja',
			'role_en',
			'researcher_number',
			'quote',
			'specialty',
			'profile_intro',
			'stats',
		);

		foreach ($character_fields as $field) {
			$value = isset($_POST[ 'aikl_' . $field ]) ? wp_unslash($_POST[ 'aikl_' . $field ]) : '';
			update_post_meta($post_id, '_aikl_' . $field, sanitize_textarea_field((string) $value));
		}
	}
}
add_action('save_post', 'aikl_save_post_meta');

function aikl_sanitize_json_meta_string(string $value): string {
	$decoded = json_decode($value, true);

	if (! is_array($decoded)) {
		return '[]';
	}

	return wp_json_encode(aikl_sanitize_json_meta_value($decoded), JSON_UNESCAPED_UNICODE);
}

function aikl_sanitize_json_meta_value($value) {
	if (is_array($value)) {
		$sanitized = array();

		foreach ($value as $key => $item) {
			$sanitized_key               = is_string($key) ? sanitize_key($key) : $key;
			$sanitized[ $sanitized_key ] = aikl_sanitize_json_meta_value($item);
		}

		return $sanitized;
	}

	if (is_bool($value) || is_int($value) || is_float($value) || null === $value) {
		return $value;
	}

	return sanitize_text_field((string) $value);
}

function aikl_convert_legacy_race_picks_to_json(int $post_id): array {
	if (! function_exists('aikl_parse_pipe_rows')) {
		return array();
	}

	$rows = aikl_parse_pipe_rows((string) get_post_meta($post_id, '_aikl_race_picks', true));
	$data = array();

	foreach ($rows as $index => $row) {
		$horse_text = (string) ($row[1] ?? '');
		$number     = '';
		$name       = $horse_text;

		if (preg_match('/^(\d+)\s*(.+)$/u', $horse_text, $matches)) {
			$number = $matches[1];
			$name   = $matches[2];
		}

		$data[] = array(
			'sort'               => $index + 1,
			'type'               => '',
			'label'              => $row[0] ?? '',
			'mark'               => '',
			'horse_number'       => $number,
			'horse_name'         => $name,
			'comment'            => $row[2] ?? '',
			'confidence_code'    => '',
			'confidence_percent' => isset($row[3]) ? (int) preg_replace('/\D+/', '', (string) $row[3]) : 0,
			'scores'             => array(
				'total'     => isset($row[4]) ? (int) $row[4] : 0,
				'index'     => isset($row[5]) ? (int) $row[5] : 0,
				'bloodline' => isset($row[6]) ? (int) $row[6] : 0,
				'pace'      => isset($row[7]) ? (int) $row[7] : 0,
				'training'  => isset($row[8]) ? (int) $row[8] : 0,
			),
		);
	}

	return $data;
}

function aikl_convert_legacy_race_results_to_json(int $post_id): array {
	if (! function_exists('aikl_parse_pipe_rows')) {
		return array();
	}

	$rows = aikl_parse_pipe_rows((string) get_post_meta($post_id, '_aikl_race_results', true));
	$data = array();

	foreach ($rows as $row) {
		$place   = isset($row[0]) ? (int) preg_replace('/\D+/', '', (string) $row[0]) : 0;
		$popular = isset($row[3]) ? (int) preg_replace('/\D+/', '', (string) $row[3]) : 0;
		$odds    = isset($row[4]) ? (float) preg_replace('/[^0-9.]+/', '', (string) $row[4]) : 0;

		$data[] = array(
			'place'        => $place,
			'horse_number' => $row[1] ?? '',
			'horse_name'   => $row[2] ?? ($row[1] ?? ''),
			'popular'      => $popular,
			'odds'         => $odds,
			'mark'         => $row[5] ?? '',
		);
	}

	return $data;
}

function aikl_convert_legacy_race_bets_to_json(int $post_id): array {
	if (! function_exists('aikl_parse_pipe_rows')) {
		return array();
	}

	$rows = aikl_parse_pipe_rows((string) get_post_meta($post_id, '_aikl_race_bets', true));
	$data = array();

	foreach ($rows as $index => $row) {
		$data[] = array(
			'sort'         => $index + 1,
			'type'         => '',
			'type_label'   => $row[0] ?? '',
			'ticket'       => $row[1] ?? '',
			'stake'        => isset($row[2]) ? (int) preg_replace('/\D+/', '', (string) $row[2]) : 0,
			'result'       => '',
			'result_label' => $row[3] ?? '',
			'payout'       => isset($row[4]) ? (int) preg_replace('/\D+/', '', (string) $row[4]) : 0,
			'comment'      => $row[5] ?? '',
		);
	}

	return $data;
}
