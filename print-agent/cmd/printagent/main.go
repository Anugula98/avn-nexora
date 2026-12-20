// Command printagent is the AVN Nexora label print agent.
//
//	printagent enrol -server https://example.com -code ABCD-EFGH-JKLM -printer zebra-1="ZDesigner ZD220"@203
//	printagent run
//	printagent check-zpl label.zpl
package main

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/base64"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/avn-nexora/printagent/internal/agent"
)

// version is set at build time: go build -ldflags "-X main.version=1.0.0"
var version = "0.1.0-dev"

const usage = `AVN Nexora print agent ` + "%s" + `

  printagent enrol  -server URL -code CODE [-printer code=queue@dpi]... [-dir DIR]
  printagent run    [-dir DIR] [-dry-run-dir DIR] [-once]
  printagent selftest [-dir DIR] [-dry-run-dir DIR]
  printagent check-zpl FILE
  printagent version

Data directory default: %s
`

func defaultDir() string {
	if pd := os.Getenv("ProgramData"); pd != "" {
		return filepath.Join(pd, "AVNPrintAgent")
	}
	home, _ := os.UserHomeDir()
	return filepath.Join(home, ".avnprintagent")
}

type printerFlags []agent.PrinterConfig

var printerSpec = regexp.MustCompile(`^([a-z0-9-]+)=(.+)@(203|300|600)$`)

func (p *printerFlags) String() string { return fmt.Sprint(len(*p), " printer(s)") }

func (p *printerFlags) Set(v string) error {
	m := printerSpec.FindStringSubmatch(v)
	if m == nil {
		return fmt.Errorf("use code=Windows printer name@dpi, for example zebra-1=\"ZDesigner ZD220\"@203")
	}
	dpi, _ := strconv.Atoi(m[3])
	*p = append(*p, agent.PrinterConfig{Code: m[1], WindowsQueue: m[2], DPI: dpi})
	return nil
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintf(os.Stderr, usage, version, defaultDir())
		os.Exit(2)
	}
	var err error
	switch os.Args[1] {
	case "enrol":
		err = enrol(os.Args[2:])
	case "run":
		err = run(os.Args[2:])
	case "selftest":
		err = selftest(os.Args[2:])
	case "check-zpl":
		err = checkZPL(os.Args[2:])
	case "version":
		fmt.Println(version)
	default:
		fmt.Fprintf(os.Stderr, usage, version, defaultDir())
		os.Exit(2)
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(1)
	}
}

func enrol(args []string) error {
	fs := flag.NewFlagSet("enrol", flag.ExitOnError)
	server := fs.String("server", "", "server address, for example https://example.com")
	code := fs.String("code", "", "one-time enrolment code from the admin screen")
	dir := fs.String("dir", defaultDir(), "data directory")
	unprotected := fs.Bool("allow-unprotected-key", false, "testing only: keep the key without Windows protection")
	var printers printerFlags
	fs.Var(&printers, "printer", "a printer this PC may print to: code=Windows name@dpi (repeat for more)")
	_ = fs.Parse(args)
	url, err := agent.ValidateServerURL(*server)
	if err != nil {
		return err
	}
	if *code == "" || len(printers) == 0 {
		return fmt.Errorf("-code and at least one -printer are required")
	}
	paths := agent.Paths{Dir: *dir}
	if _, err := os.Stat(paths.Config()); err == nil {
		return fmt.Errorf("%s already exists: this PC is enrolled. Revoke the agent on the server and delete the folder to start over", paths.Config())
	}
	protection, err := agent.DefaultProtection(*unprotected)
	if err != nil {
		return err
	}
	pub, priv, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		return err
	}
	protected, err := agent.Protect(protection, priv.Seed())
	if err != nil {
		return fmt.Errorf("cannot protect the private key, so nothing was saved: %w", err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	res, err := agent.Enrol(ctx, &http.Client{Timeout: 30 * time.Second}, url, *code,
		base64.StdEncoding.EncodeToString(pub), version)
	if err != nil {
		return err
	}
	cfg := &agent.Config{
		Server: url, AgentID: res.AgentID, ServerPublicKey: res.ServerPublicKey,
		PollSeconds: res.PollSeconds, KeyProtection: protection,
		PrivateKey: base64.StdEncoding.EncodeToString(protected), Printers: printers,
	}
	if err := cfg.Save(paths); err != nil {
		return err
	}
	fmt.Printf("Enrolled as agent %d. Settings saved in %s\n", res.AgentID, paths.Dir)
	fmt.Println("Run it as the same Windows account:  printagent run")
	return nil
}

func run(args []string) error {
	fs := flag.NewFlagSet("run", flag.ExitOnError)
	dir := fs.String("dir", defaultDir(), "data directory")
	dry := fs.String("dry-run-dir", "", "write orders to files here instead of printing (testing)")
	once := fs.Bool("once", false, "do one round and exit")
	_ = fs.Parse(args)
	paths := agent.Paths{Dir: *dir}
	cfg, err := agent.LoadConfig(paths)
	if err != nil {
		return err
	}
	key, err := cfg.SigningKey()
	if err != nil {
		return err
	}
	serverKey, _ := agent.ParseServerKey(cfg.ServerPublicKey)
	store, err := agent.OpenStore(paths.State(), time.Now)
	if err != nil {
		return err
	}
	var printer agent.Printer = agent.NewSystemPrinter()
	if *dry != "" {
		printer = agent.FilePrinter{Dir: *dry}
	}
	a := &agent.Agent{
		Config: cfg, ServerKey: serverKey, Server: agent.NewClient(cfg.Server, cfg.AgentID, key),
		Store: store, Printer: printer, Now: time.Now,
		Log: log.New(os.Stderr, "printagent ", log.LstdFlags),
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if *once {
		if ids, err := store.RecoverInterrupted(); err != nil {
			return err
		} else if len(ids) > 0 {
			a.Log.Printf("interrupted orders reported as failed: %v", ids)
		}
		return a.RunOnce(ctx)
	}
	a.Log.Printf("agent %d running against %s (%d printer(s))", cfg.AgentID, cfg.Server, len(cfg.Printers))
	return a.Run(ctx)
}

func selftest(args []string) error {
	fs := flag.NewFlagSet("selftest", flag.ExitOnError)
	dir := fs.String("dir", defaultDir(), "data directory")
	dry := fs.String("dry-run-dir", "", "check this folder instead of real printers")
	_ = fs.Parse(args)
	cfg, err := agent.LoadConfig(agent.Paths{Dir: *dir})
	if err != nil {
		return err
	}
	var key ed25519.PrivateKey
	unlock := func() error {
		var err error
		key, err = cfg.SigningKey()
		return err
	}
	var printer agent.Printer = agent.NewSystemPrinter()
	if *dry != "" {
		printer = agent.FilePrinter{Dir: *dry}
	}
	// The client needs the key, so build it after the unlock check inside SelfTest.
	identity := lazyIdentity{get: func() agent.Identity { return agent.NewClient(cfg.Server, cfg.AgentID, key) }}
	failed := 0
	for _, c := range agent.SelfTest(context.Background(), cfg, unlock, identity, printer, time.Now) {
		mark := "ok  "
		if !c.OK {
			mark, failed = "FAIL", failed+1
		}
		fmt.Printf("%s %s: %s\n", mark, c.Name, c.Detail)
	}
	if failed > 0 {
		return fmt.Errorf("%d check(s) failed", failed)
	}
	fmt.Println("All checks passed. Nothing was printed.")
	return nil
}

// lazyIdentity builds the client only after the key has been unlocked.
type lazyIdentity struct{ get func() agent.Identity }

func (l lazyIdentity) WhoAmI(ctx context.Context) (*agent.WhoAmI, error) { return l.get().WhoAmI(ctx) }

func checkZPL(args []string) error {
	if len(args) != 1 {
		return fmt.Errorf("usage: printagent check-zpl FILE")
	}
	raw, err := os.ReadFile(args[0])
	if err != nil {
		return err
	}
	bad := agent.FindDisallowed(string(raw))
	if len(bad) > 0 {
		return fmt.Errorf("NOT SAFE to print: %s", strings.Join(bad, ", "))
	}
	fmt.Println("OK: only allowed commands")
	return nil
}
