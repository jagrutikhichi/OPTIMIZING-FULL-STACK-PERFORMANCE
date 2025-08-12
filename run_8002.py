from app import create_app

app = create_app()

@app.before_request
def log_instance():
    print("⚙️  Handling request on PORT 8002")

if __name__ == "__main__":
    app.run(port=8002, debug=True)
