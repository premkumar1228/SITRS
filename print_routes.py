from app import create_app
app = create_app()
with open('routes.txt', 'w', encoding='utf-8') as f:
    for r in sorted(app.url_map.iter_rules(), key=lambda x: x.rule):
        f.write(f"{r.rule} -> {r.endpoint} -> {','.join(sorted(r.methods))}\n")
print('Wrote routes.txt')
