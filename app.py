from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from graph import ShapeAgentGraph
from shape_state import ShapeState

app = Flask(__name__, static_folder="static")
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
CORS(app)

state = ShapeState()
graph = ShapeAgentGraph(state)
APP_VERSION = 'parser-fixed-building-1'


@app.after_request
def add_no_cache_headers(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response


@app.route('/')
def index():
    return send_from_directory('static', 'index.html')


@app.route('/api/command', methods=['POST'])
def handle_text_command():
    data = request.get_json() or {}
    text = data.get('text', '')
    if not text:
        return jsonify({'error': 'no text provided'}), 400

    result = graph.run_text(text)
    result['version'] = APP_VERSION
    if not result['ok']:
        return jsonify(result), 400
    return jsonify(result)


@app.route('/api/json_command', methods=['POST'])
def handle_json_command():
    result = graph.run_json(request.get_json() or {})
    result['version'] = APP_VERSION
    if not result['ok']:
        return jsonify(result), 400
    return jsonify(result)


@app.route('/api/state', methods=['GET'])
def get_state():
    return jsonify({
        'version': APP_VERSION,
        'state': state.state,
        'geometry_payload': state.to_geometry_payload(),
        'metrics': state.get_metrics(),
        'graph_trace': ['State'],
        'trace': ['State'],
        'route': 'state',
    })


@app.route('/api/reset', methods=['POST'])
def reset_state():
    return jsonify({
        'version': APP_VERSION,
        'state': state.reset(),
        'geometry_payload': state.to_geometry_payload(),
        'metrics': state.get_metrics(),
        'graph_trace': ['Reset'],
        'trace': ['Reset'],
        'route': 'reset',
    })


@app.route('/api/debug', methods=['GET'])
def debug():
    sample = graph.run_text('\u5411\u5357 \u5efa\u4e00\u4e2a10m\u9ad8\u7684cutain \u4e24\u5c42\u9ad8\u7684\u4f4f\u5b85')
    state.reset()
    return jsonify({
        'version': APP_VERSION,
        'graph_trace': ['Debug'],
        'sample_command_trace': sample['graph_trace'],
        'sample_route': sample['route'],
        'sample_metrics': sample['metrics'],
    })


if __name__ == '__main__':
    print(f"Shape agent backend version: {APP_VERSION}")
    print("Open http://127.0.0.1:5055")
    app.run(debug=True, port=5055, use_reloader=False)
