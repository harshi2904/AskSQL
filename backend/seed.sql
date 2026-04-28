CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    region TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    signup_date DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    sku TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL,
    status TEXT NOT NULL DEFAULT 'paid',
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_orders_ordered_at ON orders(ordered_at);
CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_product_id ON orders(product_id);

INSERT INTO customers (full_name, email, region, status, signup_date) VALUES
('Avery Johnson', 'avery@example.com', 'North America', 'active', '2025-01-12'),
('Maya Patel', 'maya@example.com', 'Asia Pacific', 'active', '2025-02-03'),
('Noah Smith', 'noah@example.com', 'Europe', 'active', '2025-03-18'),
('Sophia Garcia', 'sophia@example.com', 'North America', 'active', '2025-04-20'),
('Liam Chen', 'liam@example.com', 'Asia Pacific', 'inactive', '2025-05-08')
ON CONFLICT (email) DO NOTHING;

INSERT INTO products (sku, name, category, unit_price, is_active) VALUES
('ANL-001', 'Analytics Pro Seat', 'Software', 79.00, TRUE),
('CRM-002', 'CRM Starter Seat', 'Software', 39.00, TRUE),
('SUP-003', 'Priority Support', 'Services', 249.00, TRUE),
('TRN-004', 'Onboarding Workshop', 'Services', 899.00, TRUE)
ON CONFLICT (sku) DO NOTHING;

INSERT INTO orders (customer_id, product_id, quantity, unit_price, status, ordered_at) VALUES
(1, 1, 8, 79.00, 'paid', date_trunc('month', CURRENT_DATE - INTERVAL '1 month') + INTERVAL '2 days'),
(1, 3, 1, 249.00, 'paid', date_trunc('month', CURRENT_DATE - INTERVAL '1 month') + INTERVAL '3 days'),
(2, 1, 12, 79.00, 'paid', date_trunc('month', CURRENT_DATE - INTERVAL '1 month') + INTERVAL '5 days'),
(2, 4, 1, 899.00, 'paid', date_trunc('month', CURRENT_DATE - INTERVAL '1 month') + INTERVAL '8 days'),
(3, 2, 15, 39.00, 'paid', date_trunc('month', CURRENT_DATE - INTERVAL '1 month') + INTERVAL '9 days'),
(4, 3, 2, 249.00, 'refunded', date_trunc('month', CURRENT_DATE - INTERVAL '1 month') + INTERVAL '11 days'),
(4, 1, 5, 79.00, 'paid', CURRENT_DATE - INTERVAL '6 days'),
(5, 2, 7, 39.00, 'paid', CURRENT_DATE - INTERVAL '3 days');
