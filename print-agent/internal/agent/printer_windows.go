//go:build windows

package agent

import (
	"errors"
	"fmt"
	"syscall"
	"unsafe"
)

// Raw printing through the Windows spooler (winspool.drv). Not run in the Linux test setup:
// it must be proven on a real Windows PC and printer (print-agent/README.md, "Before go-live").

var (
	winspool         = syscall.NewLazyDLL("winspool.drv")
	procOpenPrinter  = winspool.NewProc("OpenPrinterW")
	procStartDoc     = winspool.NewProc("StartDocPrinterW")
	procStartPage    = winspool.NewProc("StartPagePrinter")
	procWritePrinter = winspool.NewProc("WritePrinter")
	procEndPage      = winspool.NewProc("EndPagePrinter")
	procEndDoc       = winspool.NewProc("EndDocPrinter")
	procClosePrinter = winspool.NewProc("ClosePrinter")
)

type docInfo1 struct {
	docName    *uint16
	outputFile *uint16
	datatype   *uint16
}

// SpoolerPrinter prints raw data to a Windows print queue.
type SpoolerPrinter struct{}

// NewSystemPrinter returns the printer for this operating system.
func NewSystemPrinter() Printer { return SpoolerPrinter{} }

// Check opens and closes the queue. It sends nothing to the printer.
func (SpoolerPrinter) Check(queue string) error {
	name, err := syscall.UTF16PtrFromString(queue)
	if err != nil {
		return err
	}
	var handle syscall.Handle
	if r, _, e := procOpenPrinter.Call(uintptr(unsafe.Pointer(name)), uintptr(unsafe.Pointer(&handle)), 0); r == 0 {
		return fmt.Errorf("cannot open printer %q (is the name exactly as in Windows?): %w", queue, e)
	}
	procClosePrinter.Call(uintptr(handle))
	return nil
}

// Print sends data to the queue as a RAW document, so the printer receives the ZPL untouched.
func (SpoolerPrinter) Print(queue string, data []byte) error {
	name, err := syscall.UTF16PtrFromString(queue)
	if err != nil {
		return err
	}
	var handle syscall.Handle
	if r, _, e := procOpenPrinter.Call(uintptr(unsafe.Pointer(name)), uintptr(unsafe.Pointer(&handle)), 0); r == 0 {
		return fmt.Errorf("cannot open printer %q: %w", queue, e)
	}
	defer procClosePrinter.Call(uintptr(handle))

	docName, _ := syscall.UTF16PtrFromString("AVN Nexora labels")
	datatype, _ := syscall.UTF16PtrFromString("RAW")
	info := docInfo1{docName: docName, datatype: datatype}
	if r, _, e := procStartDoc.Call(uintptr(handle), 1, uintptr(unsafe.Pointer(&info))); r == 0 {
		return fmt.Errorf("StartDocPrinter: %w", e)
	}
	ended := false
	defer func() {
		if !ended {
			procEndDoc.Call(uintptr(handle))
		}
	}()
	if r, _, e := procStartPage.Call(uintptr(handle)); r == 0 {
		return fmt.Errorf("StartPagePrinter: %w", e)
	}
	for sent := 0; sent < len(data); {
		var written uint32
		chunk := data[sent:]
		r, _, e := procWritePrinter.Call(uintptr(handle), uintptr(unsafe.Pointer(&chunk[0])),
			uintptr(len(chunk)), uintptr(unsafe.Pointer(&written)))
		if r == 0 {
			return fmt.Errorf("WritePrinter: %w", e)
		}
		if written == 0 {
			return errors.New("WritePrinter wrote nothing")
		}
		sent += int(written)
	}
	if r, _, e := procEndPage.Call(uintptr(handle)); r == 0 {
		return fmt.Errorf("EndPagePrinter: %w", e)
	}
	ended = true
	if r, _, e := procEndDoc.Call(uintptr(handle)); r == 0 {
		return fmt.Errorf("EndDocPrinter: %w", e)
	}
	return nil
}
