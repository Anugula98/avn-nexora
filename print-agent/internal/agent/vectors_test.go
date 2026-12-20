package agent

import (
	"crypto/ed25519"
	"encoding/base64"
	"encoding/json"
	"os"
	"reflect"
	"strings"
	"testing"
	"time"
)

// testdata/vectors.json is produced by the Django server's own code (backend/labelprint/security.py
// and backend/labels/zpl.py). If these tests pass, the agent and the server agree byte for byte.
type vectors struct {
	AgentSeed    string `json:"agent_seed"`
	ServerPublic string `json:"server_public"`
	Request      struct {
		Method, Path, Timestamp, Nonce, Body, Message, Signature string
	} `json:"request"`
	Task    Task `json:"task"`
	Scripts []struct {
		Name   string `json:"name"`
		ZPL    string `json:"zpl"`
		Repeat *struct {
			Char  string `json:"char"`
			Count int    `json:"count"`
		} `json:"repeat"`
		Expected []string `json:"expected"`
	} `json:"scripts"`
}

func loadVectors(t *testing.T) vectors {
	t.Helper()
	raw, err := os.ReadFile("../../testdata/vectors.json")
	if err != nil {
		t.Fatal(err)
	}
	var v vectors
	if err := json.Unmarshal(raw, &v); err != nil {
		t.Fatal(err)
	}
	return v
}

func TestRequestSignatureMatchesServer(t *testing.T) {
	v := loadVectors(t)
	r := v.Request
	if got := string(RequestMessage(r.Method, r.Path, r.Timestamp, r.Nonce, []byte(r.Body))); got != r.Message {
		t.Fatalf("message differs from the server's:\n go: %q\npy: %q", got, r.Message)
	}
	seed, _ := base64.StdEncoding.DecodeString(v.AgentSeed)
	key := ed25519.NewKeyFromSeed(seed)
	// Ed25519 is deterministic, so the signatures must be identical.
	if got := SignRequest(key, r.Method, r.Path, r.Timestamp, r.Nonce, []byte(r.Body)); got != r.Signature {
		t.Fatalf("signature differs from the server's:\n go: %s\npy: %s", got, r.Signature)
	}
}

func TestServerSignedTaskVerifies(t *testing.T) {
	v := loadVectors(t)
	if got := string(TaskMessage(v.Task)); got != v.Task.signatureMessage() {
		t.Fatalf("task message differs:\n go: %q", got)
	}
	key, err := ParseServerKey(v.ServerPublic)
	if err != nil {
		t.Fatal(err)
	}
	now := time.Date(2026, 12, 19, 0, 0, 0, 0, time.UTC)
	if err := VerifyTask(key, v.Task, now); err != nil {
		t.Fatalf("a genuine order was refused: %v", err)
	}
}

func (t Task) signatureMessage() string {
	raw, _ := os.ReadFile("../../testdata/vectors.json")
	var v struct {
		Task struct {
			Message string `json:"message"`
		} `json:"task"`
	}
	_ = json.Unmarshal(raw, &v)
	return v.Task.Message
}

func TestAllowListAgreesWithServerOnEveryVector(t *testing.T) {
	v := loadVectors(t)
	if len(v.Scripts) < 25 {
		t.Fatalf("expected the full vector set, got %d", len(v.Scripts))
	}
	for _, s := range v.Scripts {
		script := s.ZPL
		if s.Repeat != nil {
			script = strings.Repeat(s.Repeat.Char, s.Repeat.Count)
		}
		got := FindDisallowed(script)
		if len(got) == 0 && len(s.Expected) == 0 {
			continue
		}
		if !reflect.DeepEqual(got, s.Expected) {
			t.Errorf("%s: go=%v server=%v", s.Name, got, s.Expected)
		}
	}
}
