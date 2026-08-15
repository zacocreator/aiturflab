<?php
/**
 * Single race template.
 *
 * @package AI_Keiba_Lab
 */

get_header();

while (have_posts()) :
	the_post();

	$post_id            = get_the_ID();
	$race_date          = aikl_get_meta($post_id, 'race_date');
	$race_grade         = aikl_get_meta($post_id, 'race_grade', 'G3');
	$race_notice        = aikl_get_meta($post_id, 'race_notice');
	$confidence_summary = aikl_get_race_scalar_meta($post_id, 'race_confidence_summary', get_the_excerpt(), 'race_confidence');
	$confidence_score   = max(0, min(100, (int) aikl_get_meta($post_id, 'race_confidence_score', '75')));
	$picks              = aikl_race_pick_entries($post_id);
	$entry_table_rows   = aikl_race_entry_table_entries($post_id);
	$results            = aikl_race_results_entries($post_id);
	$bets               = aikl_race_bet_entries($post_id);
	$basic_items        = aikl_race_basic_info_items($post_id);
	$commentary         = aikl_get_meta($post_id, 'race_commentary', get_the_excerpt());
	$review             = aikl_get_meta($post_id, 'race_review', wp_strip_all_tags(get_the_content()));
	$conclusion         = aikl_get_meta($post_id, 'race_conclusion', $confidence_summary);
	$is_finalized       = aikl_race_is_finalized($post_id);
	$character_profile  = aikl_get_character_profile(aikl_get_prediction_character_id($post_id));
	$score_labels       = array('総合', '指数', '血統', '展開', '調教');
	$entry_score_labels = array('total' => '総合', 'index' => '指数', 'bloodline' => '血統', 'pace' => '展開', 'training' => '調教');
	$hero_image         = get_the_post_thumbnail($post_id, 'large', array('class' => 'race-basic-hero__image'));
	?>
	<section class="race-single-hero">
		<div class="container">
			<?php aikl_render_breadcrumbs(); ?>
			<h1 class="race-single-hero__title"><?php echo esc_html(trim($race_date . ' ' . get_the_title())); ?></h1>
		</div>
	</section>

	<section class="race-single-content">
		<div class="container race-single-stack">
			<article class="race-panel race-panel--basic">
				<?php if ($is_finalized && $race_notice) : ?>
					<div class="race-result-banner">
						<span class="race-result-banner__icon" aria-hidden="true">✓</span>
						<span><?php echo esc_html($race_notice); ?></span>
					</div>
				<?php endif; ?>

				<div class="race-panel__head race-panel__head--between">
					<div class="race-section-kicker">
						<span class="race-section-kicker__bar" aria-hidden="true"></span>
						<h2><?php esc_html_e('レース基本情報', 'ai-keiba-lab'); ?></h2>
					</div>
					<span class="race-grade-badge"><?php echo esc_html($race_grade); ?></span>
				</div>

				<?php if ($hero_image) : ?>
					<div class="race-basic-hero"><?php echo $hero_image; ?></div>
				<?php endif; ?>

				<div class="race-basic-grid">
					<?php foreach ($basic_items as $item) : ?>
						<?php if (! empty($item['value'])) : ?>
							<div class="race-basic-grid__item">
								<span><?php echo esc_html($item['label']); ?></span>
								<strong><?php echo esc_html($item['value']); ?></strong>
							</div>
						<?php endif; ?>
					<?php endforeach; ?>
				</div>
			</article>

			<article class="race-panel">
				<div class="race-panel__head">
					<div class="race-section-label"><?php esc_html_e('Race Picks', 'ai-keiba-lab'); ?></div>
					<h2><?php esc_html_e('予想印', 'ai-keiba-lab'); ?></h2>
				</div>

				<div class="race-pick-list">
					<?php if ($picks) : ?>
						<?php foreach ($picks as $pick) : ?>
							<div class="race-pick-row race-pick-row--<?php echo esc_attr($pick['tone']); ?>">
								<div class="race-pick-row__main">
									<div class="race-pick-mark"><?php echo esc_html($pick['mark']); ?></div>
									<div class="race-pick-row__copy">
										<h3><?php echo esc_html($pick['horse']); ?></h3>
										<div class="race-pick-badges">
											<span class="race-pick-tag"><?php echo esc_html($pick['label']); ?></span>
											<?php if (! empty($pick['note'])) : ?>
												<span class="race-pick-result"><?php echo esc_html($pick['note']); ?></span>
											<?php endif; ?>
										</div>
									</div>
								</div>

								<div class="race-pick-scores">
									<?php foreach ($score_labels as $score_index => $score_label) : ?>
										<?php
										$score_value_raw = $pick['scores'][ $score_index ] ?? null;
										$has_score_value = is_numeric($score_value_raw) && (float) $score_value_raw > 0;
										$score_value     = $has_score_value ? (int) $score_value_raw : 0;
										?>
										<div class="race-score-pill race-score-pill--<?php echo esc_attr($pick['tone']); ?> race-score-pill--<?php echo esc_attr(aikl_race_score_tone($score_value)); ?>">
											<span><?php echo esc_html($score_label); ?></span>
											<strong><?php echo esc_html($has_score_value ? (string) $score_value : '-'); ?></strong>
										</div>
									<?php endforeach; ?>
								</div>
							</div>
						<?php endforeach; ?>
					<?php else : ?>
						<div class="race-panel__empty"><?php esc_html_e('予想印は準備中です。', 'ai-keiba-lab'); ?></div>
					<?php endif; ?>
				</div>
			</article>

			<article class="race-entry-table-section" aria-labelledby="race-entry-table-title">
				<div class="race-entry-table-section__head">
					<div class="race-entry-table-section__label">
						<span class="race-entry-table-section__bar" aria-hidden="true"></span>
						<span>Entry Table</span>
					</div>
					<h2 id="race-entry-table-title">出馬表・各馬データ</h2>
				</div>

				<?php if ($entry_table_rows) : ?>
					<div class="race-entry-table-scroll" tabindex="0" aria-label="出馬表・各馬データ">
						<div class="race-entry-table" role="table">
							<div class="race-entry-table__row race-entry-table__row--head" role="row">
								<div role="columnheader">印</div>
								<div role="columnheader">枠</div>
								<div role="columnheader">馬番</div>
								<div role="columnheader">馬名</div>
								<div role="columnheader">騎手</div>
								<?php foreach ($entry_score_labels as $entry_score_label) : ?>
									<div role="columnheader"><?php echo esc_html($entry_score_label); ?></div>
								<?php endforeach; ?>
								<?php for ($past_index = 1; $past_index <= 5; $past_index++) : ?>
									<div role="columnheader"><?php echo esc_html($past_index . '走前'); ?></div>
								<?php endfor; ?>
							</div>

							<?php foreach ($entry_table_rows as $entry_row) : ?>
								<div class="race-entry-table__row" role="row">
									<div class="race-entry-table__mark" role="cell"><?php echo esc_html($entry_row['mark'] ?: '−'); ?></div>
									<div role="cell">
										<?php if (! empty($entry_row['frame_number'])) : ?>
											<span class="race-entry-table__frame-number race-entry-table__frame-number--<?php echo esc_attr((string) min(8, max(1, (int) $entry_row['frame_number']))); ?>"><?php echo esc_html($entry_row['frame_number']); ?></span>
										<?php else : ?>
											<span class="race-entry-table__muted">−</span>
										<?php endif; ?>
									</div>
									<div class="race-entry-table__horse-number" role="cell"><?php echo esc_html($entry_row['horse_number'] ?: '−'); ?></div>
									<div class="race-entry-table__horse-name" role="cell"><?php echo esc_html($entry_row['horse_name'] ?: '−'); ?></div>
									<div class="race-entry-table__jockey" role="cell"><?php echo esc_html($entry_row['jockey_name'] ?: '−'); ?></div>
									<?php foreach (array_keys($entry_score_labels) as $entry_score_key) : ?>
										<?php $entry_score = (int) ($entry_row['scores'][ $entry_score_key ] ?? 0); ?>
										<div class="race-entry-table__score race-entry-table__score--<?php echo esc_attr(aikl_race_score_tone($entry_score)); ?>" role="cell">
											<?php echo esc_html($entry_score > 0 ? (string) $entry_score : '−'); ?>
										</div>
									<?php endforeach; ?>
									<?php for ($past_index = 0; $past_index < 5; $past_index++) : ?>
										<?php $past_run = $entry_row['past_runs'][ $past_index ] ?? array(); ?>
										<div class="race-entry-table-past" role="cell">
											<?php if ($past_run) : ?>
												<?php
												$past_place = (string) ($past_run['place'] ?? '');
												$past_place_number = '';
												if (preg_match('/^(\d+)(着)?$/u', $past_place, $past_place_matches)) {
													$past_place_number = $past_place_matches[1];
												}
												?>
												<div class="race-entry-table-past__top">
													<span><?php echo esc_html($past_run['date']); ?></span>
													<?php if (! empty($past_run['rating'])) : ?>
														<span class="race-entry-table-past__rating"><?php echo esc_html($past_run['rating']); ?></span>
													<?php endif; ?>
												</div>
												<div class="race-entry-table-past__course">
													<span><?php echo esc_html($past_run['venue']); ?></span>
													<span><?php echo esc_html($past_run['detail']); ?></span>
												</div>
												<div class="race-entry-table-past__result">
													<span class="race-entry-table-past__finish">
														<?php if ('' !== $past_place_number) : ?>
															<span class="race-entry-table-past__finish-number"><?php echo esc_html($past_place_number); ?></span><span class="race-entry-table-past__finish-unit">着</span>
														<?php else : ?>
															<span class="race-entry-table-past__finish-number"><?php echo esc_html($past_place); ?></span>
														<?php endif; ?>
													</span>
													<span><?php echo esc_html(str_replace('秒', '', (string) $past_run['margin'])); ?></span>
													<?php if ('' !== (string) $past_run['score']) : ?>
														<span class="race-entry-table-past__score">
															<span>指数</span>
															<strong><?php echo esc_html($past_run['score']); ?></strong>
														</span>
													<?php endif; ?>
												</div>
											<?php else : ?>
												<span class="race-entry-table__muted">−</span>
											<?php endif; ?>
										</div>
									<?php endfor; ?>
								</div>
							<?php endforeach; ?>
						</div>
					</div>
				<?php else : ?>
					<div class="race-panel__empty">出馬表データは準備中です。</div>
				<?php endif; ?>
			</article>

			<?php if ($is_finalized) : ?>
				<article class="race-panel">
					<div class="race-panel__head">
						<div class="race-section-label"><?php esc_html_e('Race Results', 'ai-keiba-lab'); ?></div>
						<h2><?php esc_html_e('レース結果', 'ai-keiba-lab'); ?></h2>
					</div>

					<?php if ($results) : ?>
						<div class="race-data-table race-data-table--results">
							<div class="race-data-table__head">
								<span><?php esc_html_e('着順', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('馬番', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('馬名', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('人気', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('オッズ', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('AI印', 'ai-keiba-lab'); ?></span>
							</div>
							<?php foreach ($results as $result) : ?>
								<div class="race-data-table__row">
									<span class="race-place-badge"><?php echo esc_html($result['place']); ?></span>
									<span><?php echo esc_html($result['number']); ?></span>
									<span><?php echo esc_html($result['horse']); ?></span>
									<span><?php echo esc_html($result['popular']); ?></span>
									<span><?php echo esc_html($result['odds']); ?></span>
									<span><?php echo esc_html($result['mark']); ?></span>
								</div>
							<?php endforeach; ?>
						</div>
					<?php else : ?>
						<div class="race-panel__empty"><?php esc_html_e('結果はまだ反映されていません。', 'ai-keiba-lab'); ?></div>
					<?php endif; ?>
				</article>
			<?php endif; ?>

			<article class="race-panel">
				<div class="race-panel__head">
					<div class="race-section-label"><?php echo esc_html($is_finalized ? __('Betting Results', 'ai-keiba-lab') : __('Betting Picks', 'ai-keiba-lab')); ?></div>
					<h2><?php echo esc_html($is_finalized ? __('買い目・投資結果', 'ai-keiba-lab') : __('買い目', 'ai-keiba-lab')); ?></h2>
				</div>

				<?php if ($bets) : ?>
					<div class="race-data-table <?php echo esc_attr($is_finalized ? 'race-data-table--bets-result' : 'race-data-table--bets-plan'); ?>">
						<div class="race-data-table__head">
							<?php if ($is_finalized) : ?>
								<span><?php esc_html_e('券種', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('買い目', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('投資額', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('結果', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('払戻額', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('解説', 'ai-keiba-lab'); ?></span>
							<?php else : ?>
								<span><?php esc_html_e('購入', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('馬番', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('金額', 'ai-keiba-lab'); ?></span>
								<span><?php esc_html_e('根拠', 'ai-keiba-lab'); ?></span>
							<?php endif; ?>
						</div>

						<?php
						$total_stake  = 0;
						$total_payout = 0;
						foreach ($bets as $bet) :
							if (preg_match('/([\d,]+)/', $bet['stake'], $stake_matches)) {
								$total_stake += (int) str_replace(',', '', $stake_matches[1]);
							}
							if (preg_match('/([\d,]+)/', $bet['payout'], $payout_matches)) {
								$total_payout += (int) str_replace(',', '', $payout_matches[1]);
							}
							?>
							<div class="race-data-table__row">
								<?php if ($is_finalized) : ?>
									<span><span class="ticket-pill"><?php echo esc_html($bet['type']); ?></span></span>
									<span><?php echo esc_html($bet['ticket']); ?></span>
									<span><?php echo esc_html($bet['stake']); ?></span>
									<span class="race-bet-result"><?php echo esc_html($bet['result']); ?></span>
									<span><?php echo esc_html($bet['payout']); ?></span>
									<span><?php echo esc_html($bet['comment']); ?></span>
								<?php else : ?>
									<span><span class="ticket-pill"><?php echo esc_html($bet['type']); ?></span></span>
									<span><?php echo esc_html($bet['ticket']); ?></span>
									<span><?php echo esc_html($bet['stake']); ?></span>
									<span><?php echo esc_html($bet['comment']); ?></span>
								<?php endif; ?>
							</div>
						<?php endforeach; ?>

						<?php if ($is_finalized && $total_stake > 0) : ?>
							<div class="race-bet-summary">
								<span><?php echo esc_html(sprintf(__('投資合計 %s円', 'ai-keiba-lab'), number_format_i18n($total_stake))); ?></span>
								<span><?php echo esc_html(sprintf(__('払戻合計 %s円', 'ai-keiba-lab'), number_format_i18n($total_payout))); ?></span>
								<span class="race-bet-summary__roi"><?php echo esc_html(sprintf(__('回収率 %.1f%%', 'ai-keiba-lab'), ($total_payout / $total_stake) * 100)); ?></span>
							</div>
						<?php endif; ?>
					</div>
				<?php else : ?>
					<div class="race-panel__empty"><?php esc_html_e('買い目は準備中です。', 'ai-keiba-lab'); ?></div>
				<?php endif; ?>
			</article>

			<article class="race-panel race-panel--copy">
				<div class="race-panel__head">
					<div class="race-section-label"><?php esc_html_e('memo', 'ai-keiba-lab'); ?></div>
					<h2><?php esc_html_e('ひとこと', 'ai-keiba-lab'); ?></h2>
				</div>
				<p><?php echo esc_html($commentary ?: __('ひとことコメントは準備中です。', 'ai-keiba-lab')); ?></p>
			</article>

			<article class="race-panel race-panel--copy">
				<div class="race-panel__head">
					<div class="race-section-label"><?php esc_html_e('Race Highlights', 'ai-keiba-lab'); ?></div>
					<h2><?php echo esc_html($is_finalized ? __('レースの振り返り', 'ai-keiba-lab') : __('レースの見どころ', 'ai-keiba-lab')); ?></h2>
				</div>
				<p><?php echo esc_html($review ?: __('解説テキストは準備中です。', 'ai-keiba-lab')); ?></p>
			</article>

			<article class="race-panel race-panel--confidence">
				<div class="race-panel__head">
					<div class="race-section-label"><?php esc_html_e('Confidence Score', 'ai-keiba-lab'); ?></div>
					<h2><?php esc_html_e('予想信頼度 / 自信度', 'ai-keiba-lab'); ?></h2>
				</div>
				<div class="race-confidence">
					<div class="race-confidence__meter">
						<div class="race-confidence__fill" style="<?php echo esc_attr('width:' . $confidence_score . '%;'); ?>"></div>
					</div>
					<span class="race-confidence__pill"><?php echo esc_html(sprintf(__('約 %d%%', 'ai-keiba-lab'), $confidence_score)); ?></span>
				</div>
				<p class="race-confidence__body"><?php echo esc_html($confidence_summary ?: __('予想信頼度の説明は準備中です。', 'ai-keiba-lab')); ?></p>
			</article>

			<article class="race-panel race-panel--copy">
				<div class="race-panel__head">
					<div class="race-section-label"><?php esc_html_e('Conclusion', 'ai-keiba-lab'); ?></div>
					<h2><?php echo esc_html($is_finalized ? __('結果の結論', 'ai-keiba-lab') : __('予想の結論', 'ai-keiba-lab')); ?></h2>
				</div>
				<p><?php echo esc_html($conclusion ?: __('結論テキストは準備中です。', 'ai-keiba-lab')); ?></p>
			</article>

			<?php if ($character_profile) : ?>
				<article class="race-panel writer-card">
					<div class="writer-card__label"><?php esc_html_e('WRITER', 'ai-keiba-lab'); ?></div>
					<div class="writer-card__content">
						<div class="writer-card__avatar">
							<?php if ($character_profile['thumbnail_html']) : ?>
								<?php echo $character_profile['thumbnail_html']; ?>
							<?php else : ?>
								<div class="writer-card__avatar-placeholder"><?php echo esc_html(mb_substr($character_profile['name'], 0, 1)); ?></div>
							<?php endif; ?>
						</div>
						<div class="writer-card__details">
							<div class="writer-card__name-row">
								<h2 class="writer-card__name"><?php echo esc_html($character_profile['name']); ?></h2>
								<?php if ($character_profile['name_en']) : ?>
									<span class="writer-card__name-en"><?php echo esc_html($character_profile['name_en']); ?></span>
								<?php endif; ?>
								<?php if ($character_profile['role']) : ?>
									<span class="writer-card__role"><?php echo esc_html($character_profile['role']); ?></span>
								<?php endif; ?>
							</div>
							<?php if ($character_profile['specialty']) : ?>
								<p class="writer-card__specialty"><?php echo esc_html($character_profile['specialty']); ?></p>
							<?php endif; ?>
							<?php if ($character_profile['intro']) : ?>
								<p class="writer-card__quote"><?php echo esc_html($character_profile['intro']); ?></p>
							<?php elseif ($character_profile['quote']) : ?>
								<p class="writer-card__quote"><?php echo esc_html($character_profile['quote']); ?></p>
							<?php endif; ?>
							<div class="writer-card__stats">
								<?php if ($character_profile['hit_rate']) : ?>
									<span><?php esc_html_e('的中率', 'ai-keiba-lab'); ?> <strong><?php echo esc_html($character_profile['hit_rate']); ?></strong></span>
								<?php endif; ?>
								<?php if ($character_profile['return_rate']) : ?>
									<span><?php esc_html_e('回収率', 'ai-keiba-lab'); ?> <strong><?php echo esc_html($character_profile['return_rate']); ?></strong></span>
								<?php endif; ?>
							</div>
						</div>
					</div>
				</article>
			<?php endif; ?>
		</div>
	</section>
	<?php
endwhile;

get_footer();
