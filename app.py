import hashlib
import json
import time
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

app = Flask(__name__, static_folder=".")
CORS(app)

# ─────────────────────────────────────────────
#  BLOCKCHAIN CORE
# ─────────────────────────────────────────────

class Block:
    def __init__(self, index, data, previous_hash="0" * 64):
        self.index         = index
        self.timestamp     = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.data          = data
        self.previous_hash = previous_hash
        self.nonce         = 0
        self.hash          = self.calculate_hash()

    def calculate_hash(self):
        block_string = json.dumps({
            "index":         self.index,
            "timestamp":     self.timestamp,
            "data":          self.data,
            "previous_hash": self.previous_hash,
            "nonce":         self.nonce,
        }, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()

    def mine_block(self, difficulty=2):
        target = "0" * difficulty
        while not self.hash.startswith(target):
            self.nonce += 1
            self.hash = self.calculate_hash()

    def to_dict(self):
        return {
            "index":         self.index,
            "timestamp":     self.timestamp,
            "data":          self.data,
            "previous_hash": self.previous_hash,
            "nonce":         self.nonce,
            "hash":          self.hash,
        }


class Blockchain:
    def __init__(self):
        self.chain      = []
        self.difficulty = 2
        genesis = Block(0, {
            "sender": "System", "receiver": "System",
            "amount": "0", "message": "Genesis Block"
        })
        genesis.mine_block(self.difficulty)
        self.chain.append(genesis)

    def get_latest_block(self):
        return self.chain[-1]

    def add_block(self, data):
        block = Block(len(self.chain), data, self.get_latest_block().hash)
        block.mine_block(self.difficulty)
        self.chain.append(block)
        return block

    def is_chain_valid(self):
        for i in range(1, len(self.chain)):
            cur  = self.chain[i]
            prev = self.chain[i - 1]
            if cur.hash != cur.calculate_hash():
                return False, i
            if cur.previous_hash != prev.hash:
                return False, i
        return True, -1

    def tamper_block(self, index, new_message):
        if 0 < index < len(self.chain):
            self.chain[index].data["message"] = new_message
            self.chain[index].timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.chain[index].nonce = 0
            self.chain[index].hash  = self.chain[index].calculate_hash()
            return True
        return False

    def to_list(self):
        return [b.to_dict() for b in self.chain]

    def compute_live_hash(self, data):
        """Compute hash for given data without mining — instant preview"""
        raw = json.dumps({
            "index":         len(self.chain),
            "timestamp":     datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "data":          data,
            "previous_hash": self.get_latest_block().hash,
            "nonce":         0,
        }, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()


# Global blockchain instance
bc = Blockchain()


# ─────────────────────────────────────────────
#  API ROUTES
# ─────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory(".", "index.html")


@app.route("/api/chain", methods=["GET"])
def get_chain():
    valid, inv_idx = bc.is_chain_valid()
    return jsonify({
        "chain":   bc.to_list(),
        "length":  len(bc.chain),
        "valid":   valid,
        "inv_idx": inv_idx,
    })


@app.route("/api/add", methods=["POST"])
def add_block():
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data"}), 400
    block = bc.add_block({
        "sender":   data.get("sender",   "Unknown"),
        "receiver": data.get("receiver", "Unknown"),
        "amount":   data.get("amount",   "0"),
        "message":  data.get("message",  ""),
    })
    valid, inv_idx = bc.is_chain_valid()
    return jsonify({
        "block":   block.to_dict(),
        "chain":   bc.to_list(),
        "valid":   valid,
        "inv_idx": inv_idx,
    })


@app.route("/api/live_hash", methods=["POST"])
def live_hash():
    """Called on every keystroke from the browser — returns hash instantly"""
    data = request.get_json()
    h = bc.compute_live_hash({
        "sender":   data.get("sender",   ""),
        "receiver": data.get("receiver", ""),
        "amount":   data.get("amount",   ""),
        "message":  data.get("message",  ""),
    })
    return jsonify({"hash": h})


@app.route("/api/tamper", methods=["POST"])
def tamper():
    data = request.get_json()
    idx  = int(data.get("index", 1))
    msg  = data.get("message", "TAMPERED!")
    ok   = bc.tamper_block(idx, msg)
    if not ok:
        return jsonify({"error": "Invalid index"}), 400
    valid, inv_idx = bc.is_chain_valid()
    return jsonify({
        "chain":   bc.to_list(),
        "valid":   valid,
        "inv_idx": inv_idx,
    })


@app.route("/api/reset", methods=["POST"])
def reset():
    global bc
    bc = Blockchain()
    return jsonify({"chain": bc.to_list(), "valid": True, "inv_idx": -1})


if __name__ == "__main__":
    print("\n" + "="*50)
    print("  ⛓  Blockchain Web App Running!")
    print("  Open: http://localhost:5000")
    print("="*50 + "\n")
    app.run(debug=True, port=5000)
