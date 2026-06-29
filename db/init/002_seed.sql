-- Minimal seed data so the stack is queryable immediately after `docker compose up`.

INSERT INTO product_categories (slug, name) VALUES
    ('home-garden', 'Home & Garden'),
    ('electronics', 'Electronics'),
    ('beauty', 'Beauty & Personal Care'),
    ('pet', 'Pet Supplies')
ON CONFLICT (slug) DO NOTHING;

INSERT INTO channels (slug, kind) VALUES
    ('meta',   'paid_social'),
    ('google', 'search'),
    ('tiktok', 'paid_social'),
    ('bol',    'marketplace'),
    ('amazon', 'marketplace')
ON CONFLICT (slug) DO NOTHING;

-- A small grid of bandit arms (channel x ad_type x angle).
INSERT INTO bandit_arms (channel_id, ad_type, angle)
SELECT c.id, t.ad_type, a.angle
FROM channels c
CROSS JOIN (VALUES ('single_image'), ('carousel'), ('short_video')) AS t(ad_type)
CROSS JOIN (VALUES ('problem_solution'), ('social_proof'), ('price_value')) AS a(angle)
WHERE c.kind IN ('paid_social','search')
ON CONFLICT (channel_id, ad_type, angle) DO NOTHING;
