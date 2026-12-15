package main

import (
	"log"
	"os"
	"path/filepath"
	"syscall"
)

func main() {
	executable, err := os.Executable()
	if err != nil {
		log.Fatal(err)
	}
	resources := filepath.Join(filepath.Dir(executable), "..", "Resources")
	app := filepath.Join(resources, "app")
	python := filepath.Join(resources, "python", "bin", "python3.13")
	if err := os.Chdir(app); err != nil {
		log.Fatal(err)
	}
	if err := os.Setenv("MAOYAN_REPORT_PACKAGED", "1"); err != nil {
		log.Fatal(err)
	}
	if err := os.Setenv("PLAYWRIGHT_BROWSERS_PATH", filepath.Join(resources, "browsers")); err != nil {
		log.Fatal(err)
	}
	args := append([]string{python, "-E", "-s", "-B", filepath.Join(app, "app.py")}, os.Args[1:]...)
	if err := syscall.Exec(python, args, os.Environ()); err != nil {
		log.Fatal(err)
	}
}
