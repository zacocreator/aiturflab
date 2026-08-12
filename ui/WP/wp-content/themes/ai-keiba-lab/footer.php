<?php
/**
 * Theme footer.
 *
 * @package AI_Keiba_Lab
 */

$brand = aikl_site_brand();
$footer_groups = aikl_footer_link_groups();
$social_links  = aikl_social_links();
?>
	</main>
	<footer class="site-footer">
		<div class="site-footer__inner container">
			<div class="site-footer__top">
				<div class="site-footer__intro">
					<div class="site-footer__logo"><?php echo esc_html($brand['english']); ?></div>
					<p class="site-footer__description"><?php echo esc_html($brand['description']); ?></p>
				</div>

				<div class="site-footer__links">
					<?php foreach ($footer_groups as $group) : ?>
						<div class="site-footer__link-group">
							<h2 class="site-footer__link-title"><?php echo esc_html($group['title']); ?></h2>
							<ul class="site-footer__link-list">
								<?php foreach ($group['links'] as $link) : ?>
									<li><a href="<?php echo esc_url($link['url']); ?>"><?php echo esc_html($link['label']); ?></a></li>
								<?php endforeach; ?>
							</ul>
						</div>
					<?php endforeach; ?>
				</div>
			</div>

			<div class="site-footer__bottom">
				<div class="site-footer__copy"><?php echo esc_html(sprintf(__('© %1$s %2$s / %3$s. All Rights Reserved.', 'ai-keiba-lab'), gmdate('Y'), $brand['english'], $brand['name'])); ?></div>
				<div class="site-footer__socials">
					<?php foreach ($social_links as $link) : ?>
						<a class="site-footer__social" href="<?php echo esc_url($link['url']); ?>"><?php echo esc_html($link['label']); ?></a>
					<?php endforeach; ?>
				</div>
			</div>
		</div>
	</footer>
</div>
<?php wp_footer(); ?>
</body>
</html>
