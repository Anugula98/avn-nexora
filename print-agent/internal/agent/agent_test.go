package agent

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/base64"
	"errors"
	"io"
	"log"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

var fixedNow = time.Date(2026, 12, 19, 10, 0, 0, 0, time.UTC)

type fakePrinter struct {
	printed []string
	fail    error
}

func (f *fakePrinter) Check(string) error { return f.fail }

func (f *fakePrinter) Print(queue string, data []byte) error {
	if f.fail != nil {
		return f.fail
	}
	f.printed = append(f.printed, queue+"|"+string(data))
	return nil
}

type fakeServer struct {
	tasks   []Task
	reports []Report
	reject  map[int64]error
	down    bool
}

func (f *fakeServer) Poll(context.Context) ([]Task, error) {
	if f.down {
		return nil, errors.New("network down")
	}
	out := f.tasks
	f.tasks = nil
	return out, nil
}

func (f *fakeServer) SendReport(_ context.Context, r Report) error {
	if f.down {
		return errors.New("network down")
	}
	if err := f.reject[r.TaskID]; err != nil {
		return err
	}
	f.reports = append(f.reports, r)
	return nil
}

type rig struct {
	a        *Agent
	srv      *fakeServer
	printer  *fakePrinter
	signer   ed25519.PrivateKey
	statePth string
}

func newRig(t *testing.T) *rig {
	t.Helper()
	pub, priv, _ := ed25519.GenerateKey(rand.Reader)
	path := filepath.Join(t.TempDir(), "state.json")
	store, err := OpenStore(path, func() time.Time { return fixedNow })
	if err != nil {
		t.Fatal(err)
	}
	r := &rig{srv: &fakeServer{reject: map[int64]error{}}, printer: &fakePrinter{}, signer: priv, statePth: path}
	r.a = &Agent{
		Config:    &Config{PollSeconds: 5, Printers: []PrinterConfig{{Code: "zebra-1", WindowsQueue: "ZD220", DPI: 203}}},
		ServerKey: pub, Server: r.srv, Store: store, Printer: r.printer,
		Log: log.New(io.Discard, "", 0), Now: func() time.Time { return fixedNow },
	}
	return r
}

func (r *rig) order(id int64, zpl string, mutate func(*Task)) Task {
	t := Task{TaskID: id, PrinterCode: "zebra-1", WindowsQueue: "ZD220", DPI: 203,
		ExpiresAt: fixedNow.Add(10 * time.Minute).Format(ExpiryLayout), ZPL: zpl, ZPLSHA256: SHA256Hex([]byte(zpl))}
	if mutate != nil {
		mutate(&t)
		if t.ZPLSHA256 == "" {
			t.ZPLSHA256 = SHA256Hex([]byte(t.ZPL))
		}
	}
	t.Signature = base64.StdEncoding.EncodeToString(ed25519.Sign(r.signer, TaskMessage(t)))
	return t
}

const goodZPL = "^XA\n^PW400\n^LL240\n^FO16,12^A0N,23^FB368,1,0,L^FH_^FDHi^FS\n^PQ1,0,1,N\n^XZ\n"

func (r *rig) round(t *testing.T) {
	t.Helper()
	if err := r.a.RunOnce(context.Background()); err != nil {
		t.Fatal(err)
	}
}

func TestPrintsAGenuineOrderOnceAndReportsIt(t *testing.T) {
	r := newRig(t)
	r.srv.tasks = []Task{r.order(1, goodZPL, nil)}
	r.round(t)
	if len(r.printer.printed) != 1 || !strings.HasPrefix(r.printer.printed[0], "ZD220|^XA") {
		t.Fatalf("printed: %v", r.printer.printed)
	}
	if len(r.srv.reports) != 1 || r.srv.reports[0].Outcome != "printed" {
		t.Fatalf("reports: %+v", r.srv.reports)
	}
	// The same order again (a replay) is ignored, not printed twice.
	r.srv.tasks = []Task{r.order(1, goodZPL, nil)}
	r.round(t)
	if len(r.printer.printed) != 1 {
		t.Fatal("a repeated order was printed twice")
	}
}

func TestRefusesAnythingThatDoesNotCheckOut(t *testing.T) {
	cases := map[string]func(*rig) Task{
		"tampered script": func(r *rig) Task {
			o := r.order(2, goodZPL, nil)
			o.ZPL = strings.Replace(o.ZPL, "^XZ", "~JR^XZ", 1)
			return o
		},
		"hash fixed to match tampered script but signature breaks": func(r *rig) Task {
			o := r.order(3, goodZPL, nil)
			o.ZPL += "^XA^XZ\n"
			o.ZPLSHA256 = SHA256Hex([]byte(o.ZPL))
			return o
		},
		"signed by another key": func(r *rig) Task {
			_, other, _ := ed25519.GenerateKey(rand.Reader)
			o := r.order(4, goodZPL, nil)
			o.Signature = base64.StdEncoding.EncodeToString(ed25519.Sign(other, TaskMessage(o)))
			return o
		},
		"expired": func(r *rig) Task {
			return r.order(5, goodZPL, func(o *Task) { o.ExpiresAt = fixedNow.Add(-time.Second).Format(ExpiryLayout) })
		},
		"unknown printer": func(r *rig) Task {
			return r.order(6, goodZPL, func(o *Task) { o.PrinterCode = "mystery" })
		},
		"other windows queue": func(r *rig) Task {
			return r.order(7, goodZPL, func(o *Task) { o.WindowsQueue = "Microsoft Print to PDF" })
		},
		"wrong dpi": func(r *rig) Task { return r.order(8, goodZPL, func(o *Task) { o.DPI = 300 }) },
		"dangerous command, validly signed": func(r *rig) Task {
			return r.order(9, "^XA~DGR:X.GRF,1,1,00^XZ", nil)
		},
	}
	for name, build := range cases {
		t.Run(name, func(t *testing.T) {
			r := newRig(t)
			r.srv.tasks = []Task{build(r)}
			r.round(t)
			if len(r.printer.printed) != 0 {
				t.Fatalf("refused order reached the printer: %v", r.printer.printed)
			}
			if len(r.srv.reports) != 1 || r.srv.reports[0].Outcome != "failed" ||
				!strings.HasPrefix(r.srv.reports[0].Error, "Refused by agent:") {
				t.Fatalf("reports: %+v", r.srv.reports)
			}
		})
	}
}

func TestCrashDuringPrintIsNeverRetried(t *testing.T) {
	r := newRig(t)
	task := r.order(10, goodZPL, nil)
	// Simulate the process dying after the order was recorded but before the result was.
	if err := r.a.Store.Begin(task.TaskID); err != nil {
		t.Fatal(err)
	}
	store2, err := OpenStore(r.statePth, func() time.Time { return fixedNow })
	if err != nil {
		t.Fatal(err)
	}
	r.a.Store = store2
	ids, err := store2.RecoverInterrupted()
	if err != nil || len(ids) != 1 {
		t.Fatalf("ids=%v err=%v", ids, err)
	}
	r.srv.tasks = []Task{task} // even if the server somehow sent it again
	r.round(t)
	if len(r.printer.printed) != 0 {
		t.Fatal("an interrupted order was printed again")
	}
	if len(r.srv.reports) != 1 || r.srv.reports[0].Outcome != "failed" ||
		!strings.Contains(r.srv.reports[0].Error, "not retried") {
		t.Fatalf("reports: %+v", r.srv.reports)
	}
}

func TestPrinterErrorIsReportedAndNotRetried(t *testing.T) {
	r := newRig(t)
	r.printer.fail = errors.New("paper out")
	r.srv.tasks = []Task{r.order(11, goodZPL, nil)}
	r.round(t)
	if len(r.srv.reports) != 1 || !strings.Contains(r.srv.reports[0].Error, "paper out") {
		t.Fatalf("reports: %+v", r.srv.reports)
	}
	r.printer.fail = nil
	r.srv.tasks = []Task{r.order(11, goodZPL, nil)}
	r.round(t)
	if len(r.printer.printed) != 0 {
		t.Fatal("a failed order was retried by the agent")
	}
}

func TestReportsSurviveAnOutageAndARestart(t *testing.T) {
	r := newRig(t)
	r.srv.tasks = []Task{r.order(12, goodZPL, nil)}
	// Network goes down right after printing: the poll works, the report does not.
	r.srv.down = false
	r.srv.reject[12] = errors.New("connection reset")
	r.round(t)
	if len(r.srv.reports) != 0 || len(r.a.Store.Pending()) != 1 {
		t.Fatal("report should be kept for later")
	}
	// Restart (new store from disk) and the network returns.
	store2, _ := OpenStore(r.statePth, func() time.Time { return fixedNow })
	r.a.Store = store2
	delete(r.srv.reject, 12)
	r.round(t)
	if len(r.srv.reports) != 1 || len(store2.Pending()) != 0 {
		t.Fatalf("reports=%+v pending=%v", r.srv.reports, store2.Pending())
	}
	if len(r.printer.printed) != 1 {
		t.Fatal("printed more than once")
	}
}

func TestAConflictFromTheServerDropsTheReport(t *testing.T) {
	r := newRig(t)
	r.srv.tasks = []Task{r.order(13, goodZPL, nil)}
	r.srv.reject[13] = &APIError{Status: 409, Detail: "already something else"}
	r.round(t)
	if len(r.a.Store.Pending()) != 0 {
		t.Fatal("a report the server can never accept should not be kept forever")
	}
}

func TestDamagedStateFileIsNotIgnored(t *testing.T) {
	path := filepath.Join(t.TempDir(), "state.json")
	_ = os.WriteFile(path, []byte("{not json"), 0o600)
	if _, err := OpenStore(path, time.Now); err == nil {
		t.Fatal("a damaged state file must stop the agent, not reset its memory")
	}
}

func TestServerURLRules(t *testing.T) {
	for _, ok := range []string{"https://shop.example.com", "http://localhost:8000", "http://127.0.0.1:9"} {
		if _, err := ValidateServerURL(ok); err != nil {
			t.Errorf("%s should be allowed: %v", ok, err)
		}
	}
	for _, bad := range []string{"http://shop.example.com", "ftp://x", "shop.example.com", ""} {
		if _, err := ValidateServerURL(bad); err == nil {
			t.Errorf("%q should be refused", bad)
		}
	}
}

func TestFilePrinterWritesWhatItWasGiven(t *testing.T) {
	dir := t.TempDir()
	p := FilePrinter{Dir: dir, Now: func() time.Time { return fixedNow }}
	if err := p.Print("ZDesigner ZD220", []byte(goodZPL)); err != nil {
		t.Fatal(err)
	}
	files, _ := filepath.Glob(filepath.Join(dir, "*.zpl"))
	raw, _ := os.ReadFile(files[0])
	if len(files) != 1 || string(raw) != goodZPL || strings.Contains(files[0], " ") {
		t.Fatalf("files=%v", files)
	}
}
