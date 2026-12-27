from scripts.generate_demo_data import build_demo_data


def test_synthetic_dataset_is_reproducible_and_clearly_fictional():
    first = build_demo_data(seed=17, order_count=40)
    second = build_demo_data(seed=17, order_count=40)
    assert first.equals(second)
    assert first["Order ID"].str.startswith("DEMO-O").all()
    assert first["Customer Name"].str.startswith("Demo Customer").all()
    assert first["Product Name"].str.startswith("Demo ").all()
    assert set(first["Country"]) == {"Synthetic Demo"}
    assert first["Order ID"].nunique() == 40
    assert len(first) > 40
