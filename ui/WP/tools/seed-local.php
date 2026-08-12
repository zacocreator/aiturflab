<?php
/**
 * Seed sample data for the AI Keiba Lab local site.
 */

if (! defined('ABSPATH')) {
	exit('This script must be run inside WordPress.');
}

function aikl_seed_upsert_page(string $title, array $args = array()): int {
	$page = get_page_by_title($title, OBJECT, 'page');

	$postarr = array_merge(
		array(
			'post_type'    => 'page',
			'post_title'   => $title,
			'post_status'  => 'publish',
			'post_content' => '',
		),
		$args
	);

	if ($page instanceof WP_Post) {
		$postarr['ID'] = $page->ID;
		return wp_update_post($postarr, true);
	}

	return wp_insert_post($postarr, true);
}

function aikl_seed_upsert_post(string $post_type, string $title, array $args = array()): int {
	$existing = get_page_by_title($title, OBJECT, $post_type);

	$postarr = array_merge(
		array(
			'post_type'    => $post_type,
			'post_title'   => $title,
			'post_status'  => 'publish',
			'post_content' => '',
		),
		$args
	);

	if ($existing instanceof WP_Post) {
		$postarr['ID'] = $existing->ID;
		return wp_update_post($postarr, true);
	}

	return wp_insert_post($postarr, true);
}

function aikl_seed_update_meta(int $post_id, array $meta): void {
	foreach ($meta as $key => $value) {
		update_post_meta($post_id, '_aikl_' . $key, $value);
	}
}

update_option('blogname', 'AI競馬研究部');
update_option('blogdescription', 'AI Turf Lab');
update_option('permalink_structure', '/%postname%/');
flush_rewrite_rules(false);

$home_id = aikl_seed_upsert_page(
	'Home',
	array(
		'post_content' => 'AI競馬研究部のホームページです。',
	)
);

$blog_id = aikl_seed_upsert_page(
	'Columns',
	array(
		'post_content' => 'AI競馬研究部のコラム一覧ページです。',
	)
);

update_option('show_on_front', 'page');
update_option('page_on_front', $home_id);
update_option('page_for_posts', $blog_id);

wp_delete_post(1, true);
wp_delete_post(2, true);

foreach (array('予想公開中', '結果確定') as $term_name) {
	if (! term_exists($term_name, 'race_status')) {
		wp_insert_term($term_name, 'race_status');
	}
}

foreach (array('指数担当', '展開分析', '血統分析', '動画解説') as $term_name) {
	if (! term_exists($term_name, 'character_role')) {
		wp_insert_term($term_name, 'character_role');
	}
}

$races = array(
	array(
		'title'   => 'ジュライステークス',
		'excerpt' => '結果確定後の更新を反映したサンプル。AI印とレース結果を同一ページで確認できます。',
		'content' => '結果確定後に、予想の振り返りと着順の要点を追記する運用を想定しています。',
		'meta'    => array(
			'race_date'         => '2026-07-05',
			'race_grade'        => 'G3',
			'race_venue'        => '福島競馬場',
			'race_number'       => '11R',
			'race_surface'      => 'ダート',
			'race_distance'     => '1700m',
			'race_status_label' => '結果確定',
			'race_notice'       => '結果確定後に同一ページを更新したサンプルです。',
			'race_confidence'   => '本命は指数優位。対抗以下は先行力と展開利を重視した評価です。',
			'race_meta_rows'    => "発走時刻|15:45\n頭数|16頭\nペース|ミドル",
			'race_results'      => "1|ミッドナイトシフト|4人気|1:45.8|本命評価が好走\n2|サウスゲート|5人気|1:46.0|対抗評価で連対\n3|スカイライン|7人気|1:46.2|展開利を生かした",
			'race_picks'        => "本命|ミッドナイトシフト|指数優位で追走も安定。|S\n対抗|サウスゲート|先行力を高く評価。|A\n単穴|スカイライン|展開が向けば浮上。|B",
		),
		'term'    => '結果確定',
	),
	array(
		'title'   => '札幌記念',
		'excerpt' => '予想公開中のレース。結果確定後に同一ページを更新する想定です。',
		'content' => '現時点では出走想定とAI印を中心に掲載しています。',
		'meta'    => array(
			'race_date'         => '2026-08-23',
			'race_grade'        => 'G2',
			'race_venue'        => '札幌競馬場',
			'race_number'       => '11R',
			'race_surface'      => '芝',
			'race_distance'     => '2000m',
			'race_status_label' => '予想公開中',
			'race_notice'       => '予想公開中。最終見解は枠順確定後に更新します。',
			'race_confidence'   => '上位人気が拮抗。馬場バイアス込みで本命を組み立てています。',
			'race_meta_rows'    => "発走時刻|15:35\n頭数|14頭\n想定ペース|スロー",
			'race_results'      => '',
			'race_picks'        => "本命|オーシャンコースト|総合指数が安定。|S\n対抗|グランドリズム|上がり性能を評価。|A\n単穴|ラストシグナル|距離延長が魅力。|B",
		),
		'term'    => '予想公開中',
	),
	array(
		'title'   => '関屋記念',
		'excerpt' => '一覧表示用のサンプルレースです。',
		'content' => '一覧カード確認用の簡易サンプルです。',
		'meta'    => array(
			'race_date'         => '2026-08-16',
			'race_grade'        => 'G3',
			'race_venue'        => '新潟競馬場',
			'race_number'       => '11R',
			'race_surface'      => '芝',
			'race_distance'     => '1600m',
			'race_status_label' => '予想公開中',
			'race_notice'       => '一覧表示用のサンプルです。',
			'race_confidence'   => '直線の長いコース適性を重視した評価です。',
			'race_meta_rows'    => "発走時刻|15:45\n頭数|18頭",
			'race_results'      => '',
			'race_picks'        => "本命|ライトニングローア|末脚評価が高い。|S\n対抗|シルバーノート|先行粘り込みに期待。|A",
		),
		'term'    => '予想公開中',
	),
);

foreach ($races as $race) {
	$post_id = aikl_seed_upsert_post(
		'race_prediction',
		$race['title'],
		array(
			'post_excerpt' => $race['excerpt'],
			'post_content' => $race['content'],
		)
	);

	aikl_seed_update_meta($post_id, $race['meta']);
	wp_set_object_terms($post_id, array($race['term']), 'race_status', false);
}

$characters = array(
	array(
		'title'   => '野原 しすう',
		'excerpt' => '指数分析を担当する研究員。',
		'content' => 'ラップ、位置取り、指数を横断してレースを読む担当です。',
		'role'    => '指数担当',
		'meta'    => array(
			'role_ja'           => '指数担当',
			'role_en'           => 'Index Analysis Model',
			'researcher_number' => '01',
			'quote'             => '数字が崩れないレースから入るのが基本です。',
			'specialty'         => '指数分析・中距離重賞',
			'profile_intro'     => '複数の指数を重ねて、軸馬候補を定量的に絞り込みます。',
			'stats'             => "担当領域|指数分析\n得意条件|中距離重賞\n更新頻度|週次",
		),
	),
	array(
		'title'   => '風巻 てんかい',
		'excerpt' => '展開分析を担当する研究員。',
		'content' => '逃げ先行の並びや隊列想定からレースの流れを組み立てます。',
		'role'    => '展開分析',
		'meta'    => array(
			'role_ja'           => '展開分析',
			'role_en'           => 'Race Flow Analyst',
			'researcher_number' => '02',
			'quote'             => '展開が見えれば評価順はかなり整理できます。',
			'specialty'         => '展開分析・ポジション想定',
			'profile_intro'     => '先行勢の数と脚質バランスから、差し馬の浮上条件を洗い出します。',
			'stats'             => "担当領域|展開分析\n得意条件|多頭数戦\n更新頻度|週次",
		),
	),
	array(
		'title'   => '継城 ブラッド',
		'excerpt' => '血統分析を担当する研究員。',
		'content' => 'コース適性と血統背景から、人気薄の上昇余地を探します。',
		'role'    => '血統分析',
		'meta'    => array(
			'role_ja'           => '血統分析',
			'role_en'           => 'Pedigree Mapper',
			'researcher_number' => '03',
			'quote'             => '血統は馬場とコースで解像度が一気に上がります。',
			'specialty'         => '血統分析・コース適性',
			'profile_intro'     => '適性の方向性を言語化して、買い目の拾いどころを補強します。',
			'stats'             => "担当領域|血統分析\n得意条件|馬場替わり\n更新頻度|週次",
		),
	),
	array(
		'title'   => '橙野 ライブ',
		'excerpt' => '動画解説と速報更新を担当する研究員。',
		'content' => '公開後の追記ポイントを整理し、結果反映も担当します。',
		'role'    => '動画解説',
		'meta'    => array(
			'role_ja'           => '動画解説',
			'role_en'           => 'Live Update Narrator',
			'researcher_number' => '04',
			'quote'             => '結果反映まで含めて、見やすいページに整えます。',
			'specialty'         => '動画解説・速報更新',
			'profile_intro'     => 'レース公開後の更新導線や要点整理を担当します。',
			'stats'             => "担当領域|速報更新\n得意条件|当日更新\n更新頻度|開催日",
		),
	),
);

foreach ($characters as $character) {
	$post_id = aikl_seed_upsert_post(
		'character',
		$character['title'],
		array(
			'post_excerpt' => $character['excerpt'],
			'post_content' => $character['content'],
		)
	);

	aikl_seed_update_meta($post_id, $character['meta']);
	wp_set_object_terms($post_id, array($character['role']), 'character_role', false);
}

$category_ids = array();
foreach (array('データ分析', '予想コラム', '入門ガイド') as $category_name) {
	$term = get_term_by('name', $category_name, 'category');
	if (! $term) {
		$term = wp_insert_term($category_name, 'category');
		if (is_wp_error($term)) {
			continue;
		}
		$category_ids[ $category_name ] = (int) $term['term_id'];
	} else {
		$category_ids[ $category_name ] = (int) $term->term_id;
	}
}

$posts = array(
	array(
		'title'   => '2026年夏競馬を制するためのデータ活用術',
		'excerpt' => '夏競馬で有効な指標と、AI予想との付き合わせ方を整理します。',
		'content' => '日々の馬場差や位置取りの偏りをどう扱うかが、予想精度に直結します。',
		'cats'    => array('データ分析'),
	),
	array(
		'title'   => 'AI印の見方と買い目の組み立て方',
		'excerpt' => '本命、対抗、単穴の使い分けを例付きで解説します。',
		'content' => '印は順位だけではなく、信頼度と役割で読み分けると使いやすくなります。',
		'cats'    => array('入門ガイド'),
	),
	array(
		'title'   => '札幌記念で注目したい展開ポイント',
		'excerpt' => '先行勢の並びと上がり性能から、札幌記念の見どころを整理します。',
		'content' => '位置取り争いの激しさとコース替わりの影響が、上位争いの鍵になります。',
		'cats'    => array('予想コラム'),
	),
);

foreach ($posts as $index => $post_data) {
	$post_id = aikl_seed_upsert_post(
		'post',
		$post_data['title'],
		array(
			'post_excerpt' => $post_data['excerpt'],
			'post_content' => $post_data['content'],
			'post_date'    => gmdate('Y-m-d H:i:s', strtotime('-' . $index . ' day')),
		)
	);

	$post_term_ids = array();
	foreach ($post_data['cats'] as $category_name) {
		if (isset($category_ids[ $category_name ])) {
			$post_term_ids[] = $category_ids[ $category_name ];
		}
	}
	if ($post_term_ids) {
		wp_set_post_categories($post_id, $post_term_ids, false);
	}
}

echo "Seed complete.\n";
