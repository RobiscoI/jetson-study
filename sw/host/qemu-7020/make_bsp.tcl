# xsct make_bsp.tcl <xsa> <vitis workspace>
# BSP options are the values in the team's tools/generate_platform.tcl (team repo aa2e848).
if {[catch {
    lassign $argv xsa ws
    setws $ws
    platform create -name system_top -hw $xsa -no-boot-bsp -out $ws
    domain create -name standalone_ps7_cortexa9_0 -os standalone -proc ps7_cortexa9_0
    bsp setlib -name lwip211 -ver 1.8
    foreach {key value} {
        api_mode RAW_API            lwip_dhcp false
        phy_link_speed CONFIG_LINKSPEED_AUTODETECT
        tcp_snd_buf 65535           tcp_wnd 65535
        mem_size 2097152            memp_n_pbuf 1024
        memp_n_tcp_seg 1024         pbuf_pool_size 512
        n_tx_descriptors 256        n_rx_descriptors 256
    } { bsp config $key $value }
    platform generate
    puts BSP_OK
} message]} { puts stderr $::errorInfo; exit 1 }
exit 0
