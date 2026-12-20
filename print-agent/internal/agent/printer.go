package agent

import (
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"time"
)

// Printer sends raw bytes to a named printer queue.
type Printer interface {
	Print(queue string, data []byte) error
	// Check proves the queue can be opened without printing anything (used by selftest).
	Check(queue string) error
}

// FilePrinter writes each order to a file instead of a printer. It is for testing and for
// "dry run" checks on a new PC: nothing reaches a real printer.
type FilePrinter struct {
	Dir string
	Now func() time.Time
}

var unsafeName = regexp.MustCompile(`[^A-Za-z0-9._-]+`)

// Print writes data to <Dir>/<time>-<queue>.zpl.
func (f FilePrinter) Print(queue string, data []byte) error {
	if err := os.MkdirAll(f.Dir, 0o700); err != nil {
		return err
	}
	now := time.Now
	if f.Now != nil {
		now = f.Now
	}
	name := fmt.Sprintf("%s-%s.zpl", now().UTC().Format("20060102T150405.000000"), unsafeName.ReplaceAllString(queue, "_"))
	return os.WriteFile(filepath.Join(f.Dir, name), data, 0o600)
}

// Check confirms the dry-run folder can be written.
func (f FilePrinter) Check(string) error {
	if err := os.MkdirAll(f.Dir, 0o700); err != nil {
		return err
	}
	probe, err := os.CreateTemp(f.Dir, ".check-*")
	if err != nil {
		return err
	}
	name := probe.Name()
	_ = probe.Close()
	return os.Remove(name)
}
