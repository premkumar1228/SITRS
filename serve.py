import os
from app import create_app
from waitress import serve

if __name__ == '__main__':
    app = create_app()
    # Set Flask to production mode
    os.environ['FLASK_ENV'] = 'production'
    # Disable duplicate debug logging if needed
    app.logger.info("Starting Waitress server on http://0.0.0.0:8080")
    # Serve using Waitress! 
    serve(app, host='0.0.0.0', port=8080)
