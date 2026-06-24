# fpga_pilot_bridge.tcl
# Vivado Tcl Bridge for fpga-pilot
# Persistent interactive Tcl bridge, not Vivado batch mode.
# Recommended port: 10098

namespace eval fpga_pilot {
    variable server_socket ""
}

proc fpga_pilot::json_escape {s} {
    set s [string map {
        "\\" "\\\\"
        "\"" "\\\""
        "\n" "\\n"
        "\r" "\\r"
        "\t" "\\t"
    } $s]
    return $s
}

proc fpga_pilot::json_string_list {items} {
    set out "\["
    set first 1

    foreach item $items {
        set item [fpga_pilot::json_escape $item]
        if {$first} {
            append out "\"$item\""
            set first 0
        } else {
            append out ", \"$item\""
        }
    }

    append out "\]"
    return $out
}

proc fpga_pilot::project_is_open {} {
    if {[catch {current_project} proj_obj]} {
        return 0
    }

    if {$proj_obj eq ""} {
        return 0
    }

    return 1
}

proc fpga_pilot::get_state_json {} {
    set project_open false
    set project_name ""
    set project_path ""
    set top ""

    if {[fpga_pilot::project_is_open]} {
        set project_open true

        if {![catch {get_property NAME [current_project]} v]} {
            set project_name $v
        }

        if {![catch {get_property DIRECTORY [current_project]} v]} {
            set project_path $v
        }

        if {![catch {get_property TOP [current_fileset]} v]} {
            set top $v
        }
    }

    set project_name [fpga_pilot::json_escape $project_name]
    set project_path [fpga_pilot::json_escape $project_path]
    set top [fpga_pilot::json_escape $top]

    return "{\"project_open\": $project_open, \"project_name\": \"$project_name\", \"project_path\": \"$project_path\", \"top\": \"$top\"}"
}

proc fpga_pilot::list_sources_json {} {
    if {![fpga_pilot::project_is_open]} {
        return "{\"project_open\": false, \"sources\": \[\]}"
    }

    set files {}

    if {![catch {get_files -of_objects [get_filesets sources_1]} result]} {
        foreach f $result {
            lappend files $f
        }
    }

    set files_json [fpga_pilot::json_string_list $files]
    return "{\"project_open\": true, \"sources\": $files_json}"
}

proc fpga_pilot::list_constraints_json {} {
    if {![fpga_pilot::project_is_open]} {
        return "{\"project_open\": false, \"constraints\": \[\]}"
    }

    set files {}

    if {![catch {get_files -of_objects [get_filesets constrs_1]} result]} {
        foreach f $result {
            lappend files $f
        }
    }

    set files_json [fpga_pilot::json_string_list $files]
    return "{\"project_open\": true, \"constraints\": $files_json}"
}

proc fpga_pilot::list_runs_json {} {
    if {![fpga_pilot::project_is_open]} {
        return "{\"project_open\": false, \"runs\": \[\]}"
    }

    set out "\["
    set first 1

    if {![catch {get_runs} runs]} {
        foreach r $runs {
            set name $r
            set status ""
            set progress ""

            catch {set status [get_property STATUS $r]}
            catch {set progress [get_property PROGRESS $r]}

            set name [fpga_pilot::json_escape $name]
            set status [fpga_pilot::json_escape $status]
            set progress [fpga_pilot::json_escape $progress]

            set item "{\"name\": \"$name\", \"status\": \"$status\", \"progress\": \"$progress\"}"

            if {$first} {
                append out $item
                set first 0
            } else {
                append out ", $item"
            }
        }
    }

    append out "\]"
    return "{\"project_open\": true, \"runs\": $out}"
}

proc fpga_pilot::handle_command {line} {
    set line [string trim $line]

    set parts [split $line " "]
    set cmd [lindex $parts 0]
    set arg [string trim [string range $line [string length $cmd] end]]

    switch -- $cmd {
        "ping" {
            return "{\"ok\": true, \"result\": \"pong\"}"
        }
        "version" {
            set v [version -short]
            set v [fpga_pilot::json_escape $v]
            return "{\"ok\": true, \"result\": \"$v\"}"
        }
        "state" {
            set state [fpga_pilot::get_state_json]
            return "{\"ok\": true, \"result\": $state}"
        }
        "list_sources" {
            set result [fpga_pilot::list_sources_json]
            return "{\"ok\": true, \"result\": $result}"
        }
        "list_constraints" {
            set result [fpga_pilot::list_constraints_json]
            return "{\"ok\": true, \"result\": $result}"
        }
        "list_runs" {
            set result [fpga_pilot::list_runs_json]
            return "{\"ok\": true, \"result\": $result}"
        }
        "add_source" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            if {$arg eq ""} {
                return "{\"ok\": false, \"error\": \"Missing source file path\"}"
            }

            if {![file exists $arg]} {
                set msg [fpga_pilot::json_escape "Source file does not exist: $arg"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            if {[catch {add_files -fileset sources_1 $arg} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            catch {update_compile_order -fileset sources_1}

            set p [fpga_pilot::json_escape $arg]
            return "{\"ok\": true, \"result\": {\"added_source\": \"$p\"}}"
        }
        "add_constraint" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            if {$arg eq ""} {
                return "{\"ok\": false, \"error\": \"Missing constraint file path\"}"
            }

            if {![file exists $arg]} {
                set msg [fpga_pilot::json_escape "Constraint file does not exist: $arg"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            if {[catch {add_files -fileset constrs_1 $arg} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set p [fpga_pilot::json_escape $arg]
            return "{\"ok\": true, \"result\": {\"added_constraint\": \"$p\"}}"
        }
        "set_top" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            if {$arg eq ""} {
                return "{\"ok\": false, \"error\": \"Missing top module name\"}"
            }

            if {[catch {set_property top $arg [current_fileset]} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            catch {update_compile_order -fileset sources_1}

            set top [fpga_pilot::json_escape $arg]
            return "{\"ok\": true, \"result\": {\"top\": \"$top\"}}"
        }

        "launch_synth" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            if {$arg eq ""} {
                set arg "synth_1"
            }

            set run_obj [get_runs -quiet $arg]
            if {$run_obj eq ""} {
                set msg [fpga_pilot::json_escape "Run does not exist: $arg"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            if {[catch {launch_runs $arg -jobs 4} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set run_name [fpga_pilot::json_escape $arg]
            return "{\"ok\": true, \"result\": {\"launched_synth\": \"$run_name\"}}"
        }

        "launch_impl" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            if {$arg eq ""} {
                set arg "impl_1"
            }

            set run_obj [get_runs -quiet $arg]
            if {$run_obj eq ""} {
                set msg [fpga_pilot::json_escape "Run does not exist: $arg"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            if {[catch {launch_runs $arg -jobs 4} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set run_name [fpga_pilot::json_escape $arg]
            return "{\"ok\": true, \"result\": {\"launched_impl\": \"$run_name\"}}"
        }

        "get_run_status" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            if {$arg eq ""} {
                return "{\"ok\": false, \"error\": \"Missing run name\"}"
            }

            set run_obj [get_runs -quiet $arg]
            if {$run_obj eq ""} {
                set msg [fpga_pilot::json_escape "Run does not exist: $arg"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set status ""
            set progress ""

            catch {set status [get_property STATUS $run_obj]}
            catch {set progress [get_property PROGRESS $run_obj]}

            set run_name [fpga_pilot::json_escape $arg]
            set status [fpga_pilot::json_escape $status]
            set progress [fpga_pilot::json_escape $progress]

            return "{\"ok\": true, \"result\": {\"name\": \"$run_name\", \"status\": \"$status\", \"progress\": \"$progress\"}}"
        }
        "reset_run" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            if {$arg eq ""} {
                return "{\"ok\": false, \"error\": \"Missing run name\"}"
            }

            set run_obj [get_runs -quiet $arg]
            if {$run_obj eq ""} {
                set msg [fpga_pilot::json_escape "Run does not exist: $arg"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            if {[catch {reset_run $run_obj} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set run_name [fpga_pilot::json_escape $arg]
            return "{\"ok\": true, \"result\": {\"reset_run\": \"$run_name\"}}"
        }

        "create_project" {
            set parts [split $arg " "]
            set proj_name [lindex $parts 0]
            set part_name [lindex $parts end]
            # proj_path is everything between proj_name and part_name
            set args_len [string length $arg]
            set name_len [string length $proj_name]
            set part_len [string length $part_name]
            set proj_path [string trim [string range $arg [expr {$name_len + 1}] [expr {$args_len - $part_len - 2}]]]

            if {$proj_name eq ""} {
                return "{\"ok\": false, \"error\": \"Missing project name\"}"
            }
            if {$proj_path eq ""} {
                return "{\"ok\": false, \"error\": \"Missing project path\"}"
            }

            if {[catch {create_project $proj_name $proj_path -part $part_name} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set name [fpga_pilot::json_escape $proj_name]
            set path [fpga_pilot::json_escape $proj_path]
            set part [fpga_pilot::json_escape $part_name]
            return "{\"ok\": true, \"result\": {\"created_project\": \"$name\", \"path\": \"$path\", \"part\": \"$part\"}}"
        }
        "open_project" {
            if {$arg eq ""} {
                return "{\"ok\": false, \"error\": \"Missing project path\"}"
            }

            set xpr_path $arg
            if {![string match {*.xpr} $xpr_path]} {
                set xpr_path [file join $arg [file tail $arg].xpr]
            }

            if {![file exists $xpr_path]} {
                set msg [fpga_pilot::json_escape "Project file does not exist: $xpr_path"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            if {[catch {open_project $xpr_path} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set path [fpga_pilot::json_escape $xpr_path]
            return "{\"ok\": true, \"result\": {\"opened_project\": \"$path\"}}"
        }
        "close_project" {
            if {[fpga_pilot::project_is_open]} {
                catch {close_project}
            }
            return "{\"ok\": true, \"result\": {\"closed_project\": true}}"
        }
        "stop_server" {
            fpga_pilot::stop_server
            return "{\"ok\": true, \"result\": {\"server_stopped\": true}}"
        }
        "add_sim_source" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }
            if {$arg eq ""} {
                return "{\"ok\": false, \"error\": \"Missing source file path\"}"
            }
            if {![file exists $arg]} {
                set msg [fpga_pilot::json_escape "File does not exist: $arg"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }
            if {[catch {add_files -fileset sim_1 $arg} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }
            catch {update_compile_order -fileset sim_1}
            set p [fpga_pilot::json_escape $arg]
            return "{\"ok\": true, \"result\": {\"added_sim_source\": \"$p\"}}"
        }
        "set_sim_top" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }
            if {$arg eq ""} {
                return "{\"ok\": false, \"error\": \"Missing top module name\"}"
            }
            if {[catch {set_property top $arg [get_filesets sim_1]} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }
            set top [fpga_pilot::json_escape $arg]
            return "{\"ok\": true, \"result\": {\"sim_top\": \"$top\"}}"
        }
        "launch_sim" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }
            if {[catch {launch_simulation} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }
            return "{\"ok\": true, \"result\": {\"launched_sim\": true}}"
        }
        "restart_sim" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }
            # Vivado has no direct restart; close + relaunch
            catch {close_sim}
            if {[catch {launch_simulation} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }
            return "{\"ok\": true, \"result\": {\"restarted_sim\": true}}"
        }
        "run_sim" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }
            # launch_simulation runs to $finish in batch mode.
            # If time is specified, Vivado respects simulation $finish/$stop.
            if {[catch {launch_simulation} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }
            return "{\"ok\": true, \"result\": {\"run_sim\": \"ok\"}}"
        }
        "sim_is_running" {
            set running false
            catch {
                # Check if xsim process exists by looking for the sim GUI/kernel
                if {![catch {get_sim_status}]} {
                    set running true
                }
            }
            return "{\"ok\": true, \"result\": {\"running\": $running}}"
        }
        "get_sim_log" {
            set tail_n $arg
            set proj_dir [get_property DIRECTORY [current_project]]
            # Use project NAME property, not directory tail
            set proj_name ""
            catch {set proj_name [get_property NAME [current_project]]}
            if {$proj_name eq ""} {
                set proj_name [file tail $proj_dir]
            }
            # Try multiple possible log paths (Vivado version differences)
            set candidates [list \
                [file join $proj_dir ${proj_name}.sim sim_1 behav xsim simulate.log] \
                [file join $proj_dir ${proj_name}.sim sim_1 behav simulate.log] \
                [file join $proj_dir ${proj_name}.sim sim_1 behav.log] \
            ]
            set log_file ""
            foreach cand $candidates {
                if {[file exists $cand]} {
                    set log_file $cand
                    break
                }
            }
            if {$log_file eq ""} {
                return "{\"ok\": false, \"error\": \"No simulation log found. Searched paths: $candidates\"}"
            }
            set log_content ""
            if {$tail_n ne "" && [string is integer $tail_n] && $tail_n > 0} {
                if {[catch {set f [open $log_file r]} err]} {
                    set msg [fpga_pilot::json_escape $err]
                    return "{\"ok\": false, \"error\": \"$msg\"}"
                }
                set all_lines [split [read $f] "\n"]
                close $f
                set total [llength $all_lines]
                set start [expr {max(0, $total - $tail_n)}]
                set log_content [join [lrange $all_lines $start end] "\n"]
            } else {
                if {[catch {set f [open $log_file r]} err]} {
                    set msg [fpga_pilot::json_escape $err]
                    return "{\"ok\": false, \"error\": \"$msg\"}"
                }
                set log_content [read $f]
                close $f
            }
            set escaped [fpga_pilot::json_escape $log_content]
            return "{\"ok\": true, \"result\": {\"log\": \"$escaped\"}}"
        }
        "close_sim" {
            catch {close_sim}
            return "{\"ok\": true, \"result\": {\"closed_sim\": true}}"
        }
        "list_ips" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }
            set ip_list {}
            if {![catch {get_ips} all_ips]} {
                foreach ip $all_ips {
                    set name ""
                    set vlnv ""
                    catch {set name [get_property NAME $ip]}
                    catch {set vlnv [get_property VLNV $ip]}
                    set name [fpga_pilot::json_escape $name]
                    set vlnv [fpga_pilot::json_escape $vlnv]
                    lappend ip_list "{\"name\": \"$name\", \"vlnv\": \"$vlnv\"}"
                }
            }
            set out [join $ip_list ", "]
            return "{\"ok\": true, \"result\": {\"ips\": \[$out\]}}"
        }
        "create_ip" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }
            # Format: ip_name vendor library version module_name
            set parts [split $arg " "]
            set ip_name [lindex $parts 0]
            set vendor [lindex $parts 1]
            set library [lindex $parts 2]
            set version [lindex $parts 3]
            set module_name [lindex $parts 4]

            if {$ip_name eq "" || $module_name eq ""} {
                return "{\"ok\": false, \"error\": \"Usage: create_ip <name> <vendor> <library> <version> <module_name>\"}"
            }
            # Default vendor=lib=ver if unspecified
            if {$vendor eq ""} { set vendor "xilinx.com" }
            if {$library eq ""} { set library "ip" }
            if {$version eq ""} { set version "1.0" }

            if {[catch {
                create_ip -name $ip_name -vendor $vendor -library $library -version $version -module_name $module_name
            } err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }
            set mn [fpga_pilot::json_escape $module_name]
            return "{\"ok\": true, \"result\": {\"created_ip\": \"$mn\", \"name\": \"$ip_name\"}}"
        }
        "set_ip_properties" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }
            # Format: module_name PROP=VAL;;PROP=VAL;;...
            set parts [split $arg " "]
            set module_name [lindex $parts 0]
            set props_str [string trim [string range $arg [string length $module_name] end]]

            if {$module_name eq ""} {
                return "{\"ok\": false, \"error\": \"Missing module name\"}"
            }

            set ip_obj [get_ips -quiet $module_name]
            if {$ip_obj eq ""} {
                set msg [fpga_pilot::json_escape "IP not found: $module_name"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set prop_list {}
            set prop_pairs [split $props_str ";;"]
            foreach pair $prop_pairs {
                set pair [string trim $pair]
                if {$pair eq ""} { continue }
                set kv [split $pair "="]
                if {[llength $kv] >= 2} {
                    set key [string trim [lindex $kv 0]]
                    set val [string trim [join [lrange $kv 1 end] "="]]
                    lappend prop_list $key $val
                }
            }

            if {[llength $prop_list] == 0} {
                return "{\"ok\": true, \"result\": {\"configured_ip\": \"$module_name\", \"props_set\": 0}}"
            }

            if {[catch {set_property -dict $prop_list $ip_obj} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set mn [fpga_pilot::json_escape $module_name]
            set count [expr {[llength $prop_list] / 2}]
            return "{\"ok\": true, \"result\": {\"configured_ip\": \"$mn\", \"props_set\": $count}}"
        }
        "generate_ip_targets" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }
            set module_name $arg
            if {$module_name eq ""} {
                return "{\"ok\": false, \"error\": \"Missing module name\"}"
            }
            set ip_obj [get_ips -quiet $module_name]
            if {$ip_obj eq ""} {
                set msg [fpga_pilot::json_escape "IP not found: $module_name"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }
            if {[catch {generate_target all $ip_obj} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }
            set mn [fpga_pilot::json_escape $module_name]
            return "{\"ok\": true, \"result\": {\"generated_ip\": \"$mn\"}}"
        }
        "get_run_log" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            set parts [split $arg " "]
            set run_name [lindex $parts 0]
            set tail_n [lindex $parts 1]

            if {$run_name eq ""} {
                return "{\"ok\": false, \"error\": \"Missing run name\"}"
            }

            set run_obj [get_runs -quiet $run_name]
            if {$run_obj eq ""} {
                set msg [fpga_pilot::json_escape "Run does not exist: $run_name"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set log_file ""

            catch {set log_file [get_property LOG_FILE $run_obj]}
            # Fallback: try conventional path if LOG_FILE property is empty
            if {$log_file eq "" || ![file exists $log_file]} {
                set proj_dir [get_property DIRECTORY [current_project]]
                set proj_name [file tail $proj_dir]
                # Try <proj_dir>/<proj_name>.runs/<run_name>/runme.log
                set default_log [file join $proj_dir ${proj_name}.runs $run_name runme.log]
                if {[file exists $default_log]} {
                    set log_file $default_log
                } else {
                    # Try <proj_dir>/<proj_name>.runs/<run_name>/vivado.log
                    set alt_log [file join $proj_dir ${proj_name}.runs $run_name vivado.log]
                    if {[file exists $alt_log]} {
                        set log_file $alt_log
                    }
                }
            }
            if {$log_file eq "" || ![file exists $log_file]} {
                return "{\"ok\": false, \"error\": \"No log file found for run: $run_name\"}"
            }

            set log_content ""
            if {$tail_n ne "" && [string is integer $tail_n] && $tail_n > 0} {
                if {[catch {set f [open $log_file r]} err]} {
                    set msg [fpga_pilot::json_escape $err]
                    return "{\"ok\": false, \"error\": \"$msg\"}"
                }
                set all_lines [split [read $f] "\n"]
                close $f
                set total [llength $all_lines]
                set start [expr {max(0, $total - $tail_n)}]
                set log_content [join [lrange $all_lines $start end] "\n"]
            } else {
                if {[catch {set f [open $log_file r]} err]} {
                    set msg [fpga_pilot::json_escape $err]
                    return "{\"ok\": false, \"error\": \"$msg\"}"
                }
                set log_content [read $f]
                close $f
            }

            set escaped [fpga_pilot::json_escape $log_content]
            set run [fpga_pilot::json_escape $run_name]
            return "{\"ok\": true, \"result\": {\"run\": \"$run\", \"log\": \"$escaped\"}}"
        }
        "get_messages" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            set severity_filter $arg
            if {$severity_filter eq ""} {
                set severity_filter "WARNING ERROR CRITICAL_WARNING"
            }

            set messages {}

            if {[catch {set msgs [get_messages -severity $severity_filter]} err]} {
                # get_messages may fail if no messages match
                set msgs {}
            }

            set out "\["
            set first 1
            set count 0

            foreach m $msgs {
                incr count
                set sev ""
                set msg_text ""

                catch {set sev [get_property SEVERITY $m]}
                catch {set msg_text [get_property MESSAGE_TEXT $m]}

                set sev [fpga_pilot::json_escape $sev]
                set msg_text [fpga_pilot::json_escape $msg_text]

                set item "{\"severity\": \"$sev\", \"message\": \"$msg_text\"}"

                if {$first} {
                    append out $item
                    set first 0
                } else {
                    append out ", $item"
                }
            }

            append out "\]"
            return "{\"ok\": true, \"result\": {\"count\": $count, \"messages\": $out}}"
        }
        "report_utilization" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            set run_name $arg
            if {$run_name eq ""} {
                return "{\"ok\": false, \"error\": \"Missing run name\"}"
            }

            set run_obj [get_runs -quiet $run_name]
            if {$run_obj eq ""} {
                set msg [fpga_pilot::json_escape "Run does not exist: $run_name"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set status ""
            catch {set status [get_property STATUS $run_obj]}
            if {![string match -nocase "*complete*" $status]} {
                set msg [fpga_pilot::json_escape "Run is not complete: $run_name (status: $status)"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            if {[catch {open_run $run_name} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set tmpfile [file join [file dirname [get_property DIRECTORY [current_project]]] "utilization_report.txt"]
            if {[catch {report_utilization -file $tmpfile} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set report ""
            if {[file exists $tmpfile]} {
                set f [open $tmpfile r]
                set report [read $f]
                close $f
                catch {file delete $tmpfile}
            }

            set escaped [fpga_pilot::json_escape $report]
            set run [fpga_pilot::json_escape $run_name]
            return "{\"ok\": true, \"result\": {\"run\": \"$run\", \"report\": \"$escaped\"}}"
        }
        "report_timing_summary" {
            if {![fpga_pilot::project_is_open]} {
                return "{\"ok\": false, \"error\": \"No project is open\"}"
            }

            set run_name $arg
            if {$run_name eq ""} {
                return "{\"ok\": false, \"error\": \"Missing run name\"}"
            }

            set run_obj [get_runs -quiet $run_name]
            if {$run_obj eq ""} {
                set msg [fpga_pilot::json_escape "Run does not exist: $run_name"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set status ""
            catch {set status [get_property STATUS $run_obj]}
            if {![string match -nocase "*complete*" $status]} {
                set msg [fpga_pilot::json_escape "Run is not complete: $run_name (status: $status)"]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            if {[catch {open_run $run_name} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set tmpfile [file join [file dirname [get_property DIRECTORY [current_project]]] "timing_summary.txt"]
            if {[catch {report_timing_summary -file $tmpfile} err]} {
                set msg [fpga_pilot::json_escape $err]
                return "{\"ok\": false, \"error\": \"$msg\"}"
            }

            set report ""
            if {[file exists $tmpfile]} {
                set f [open $tmpfile r]
                set report [read $f]
                close $f
                catch {file delete $tmpfile}
            }

            set escaped [fpga_pilot::json_escape $report]
            set run [fpga_pilot::json_escape $run_name]
            return "{\"ok\": true, \"result\": {\"run\": \"$run\", \"report\": \"$escaped\"}}"
        }

        default {
            set msg [fpga_pilot::json_escape "Unknown command: $line"]
            return "{\"ok\": false, \"error\": \"$msg\"}"
        }
    }
}

proc fpga_pilot::accept_connection {sock addr port} {
    fconfigure $sock -buffering line -translation lf
    fileevent $sock readable [list fpga_pilot::read_from_client $sock]
}

proc fpga_pilot::read_from_client {sock} {
    if {[eof $sock]} {
        close $sock
        return
    }

    if {[gets $sock line] < 0} {
        return
    }

    set response [fpga_pilot::handle_command $line]
    puts $sock $response
    flush $sock

    close $sock
}

proc fpga_pilot::stop_server {} {
    variable server_socket

    if {$server_socket ne ""} {
        catch {close $server_socket}
        set server_socket ""
        # Small delay to let Windows release the port
        after 500
        puts "fpga-pilot Tcl Bridge stopped"
    } else {
        puts "fpga-pilot Tcl Bridge is not running"
    }
    flush stdout
}

proc fpga_pilot::start_server {{port 10098}} {
    variable server_socket

    # Close any existing server socket we still have a handle to
    if {$server_socket ne ""} {
        catch {close $server_socket}
        set server_socket ""
        after 500
    }

    # Retry up to 10 times with delay (Windows port release is slow)
    set retries 0
    while {$retries < 10} {
        if {![catch {socket -server fpga_pilot::accept_connection $port} sock]} {
            set server_socket $sock
            puts "fpga-pilot Tcl Bridge listening on port $port"
            flush stdout
            return
        }
        incr retries
        after 1000
    }

    puts "ERROR: Cannot start server on port $port after 10 retries."
    puts "  Restart Vivado to release the port."
    flush stdout
}
