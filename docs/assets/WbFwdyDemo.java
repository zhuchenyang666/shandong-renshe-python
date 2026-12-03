package demo;

import com.alibaba.fastjson.JSONObject;
import org.apache.http.HttpEntity;
import org.apache.http.client.config.RequestConfig;
import org.apache.http.client.methods.CloseableHttpResponse;
import org.apache.http.client.methods.HttpPost;
import org.apache.http.entity.ContentType;
import org.apache.http.entity.StringEntity;
import org.apache.http.impl.client.CloseableHttpClient;
import org.apache.http.impl.client.HttpClients;
import org.apache.http.util.EntityUtils;
import org.mohrss.leaf.core.tools.secure.gm.Sm4Util;
import util.Sm3Util;

import java.net.URLDecoder;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;

/**
 * 外调内 - 外部系统通过共享中心调用一体化中心内部接口，以消息中心为例
 *
 **/
public class WbFwdyDemo {

    // 超时时间（毫秒）
    private static final int TIMEOUT = 10000000;
    // 请求编码格式
    private static final String CHARSET = "UTF-8";
    // 服务调用方秘钥
    private static final String FWDYFMY = "JekK16lC8AU1emz6pFgpYA==";

    public static void main(String[] args) throws Exception {
        // ========== 1. 请求URL变量 ==========
        String requestUrl = "http://10.20.11.69:21083/tyzc-share-backend/invokeService";

        // ========== 2. 请求头变量 ==========
        String licenseKey = "82436991226e42069694024d7686e291";  //授权码
        String appCode = "csjgyyy";  //服务调用方应用编码
        String apiCode = "getMessageList"; //服务编码
        //服务调用方请求流水号，生成规则参考技术规范，三位应用代码+八位日期+九位流水号
        // 获取当前系统时间并格式化
        SimpleDateFormat sdfrq = new SimpleDateFormat("yyyyMMdd");
        String dqrq = sdfrq.format(new Date());  //业务请求时间
        String serviceReqId = "210"+dqrq+"000000085"; //注意每个请求流水号只能调用一次

        // 获取当前系统时间并格式化
        SimpleDateFormat sdf = new SimpleDateFormat("yyyyMMddHHmmssSSS");
        String serviceReqTime = sdf.format(new Date());  //业务请求时间

        Map<String, String> map = new HashMap<>();
        map.put("requestUrl", requestUrl);
        map.put("licenseKey", licenseKey);
        map.put("appCode", appCode);
        map.put("apiCode", apiCode);
        map.put("serviceReqId", serviceReqId);
        map.put("serviceReqTime", serviceReqTime);

        //组装请求体
        //接口提供方要求的入参，以下是欠薪系统入参
        JSONObject paramjson = new JSONObject();
        paramjson.put("xtbh", "ggfw");  //省级代码
        paramjson.put("ywztbh", "37060219651108045X"); //业务主体编号

        //共享中心加密签名调用
        invokeShare_Encrypt(map, paramjson);
        //不走共享中心加密签名调用
        invokeShare_No_Encrypt(map, paramjson);
    }

    public static void invokeShare_Encrypt(Map<String, String> map, JSONObject paramjson) throws Exception {
        String requestUrl = map.get("requestUrl");
        String licenseKey = map.get("licenseKey");
        String appCode = map.get("appCode");
        String apiCode = map.get("apiCode");
        String serviceReqId = map.get("serviceReqId");
        String serviceReqTime = map.get("serviceReqTime");

        // SM4加密请求体
        String encryptRequestBody = Sm4Util.encryptEcb(FWDYFMY, paramjson.toString());
        System.out.println("SM4加密后的请求体：" + encryptRequestBody);

        // 生成SM3签名
        // 签名原文拼接规则：licenseKey+appCode+apiCode+serviceReqId+serviceReqTime+加密后的请求体
        String signatureStr = licenseKey + appCode + apiCode + serviceReqId + serviceReqTime + encryptRequestBody;
        String signature = Sm3Util.sm3bcHex(signatureStr.getBytes(CHARSET));
        System.out.println("SM3生成的签名：" + signature);

        // 声明HTTP相关对象
        CloseableHttpClient httpClient = null;
        CloseableHttpResponse response = null;

        try {
            // 创建HttpClient实例
            httpClient = HttpClients.createDefault();
            // 创建HttpPost请求对象
            HttpPost httpPost = new HttpPost(requestUrl);

            // ========== 核心修改5：补充加密签名所需的请求头 ==========
            httpPost.setHeader("licenseKey", licenseKey);
            httpPost.setHeader("appCode", appCode);
            httpPost.setHeader("apiCode", apiCode);
            httpPost.setHeader("serviceReqId", serviceReqId);
            httpPost.setHeader("serviceReqTime", serviceReqTime);
            httpPost.setHeader("signature", signature);  // 新增：SM3签名

            // ========== 核心修改6：设置加密后的请求体 ==========
            StringEntity entity = new StringEntity(encryptRequestBody, CHARSET);
            httpPost.setEntity(entity);

            // 设置请求超时时间（使用常量变量）
            RequestConfig requestConfig = RequestConfig.custom()
                    .setConnectTimeout(TIMEOUT)        // 连接超时
                    .setSocketTimeout(TIMEOUT)         // 读取超时
                    .setConnectionRequestTimeout(TIMEOUT) // 连接池等待超时
                    .build();
            httpPost.setConfig(requestConfig);

            // 执行请求并打印日志
            System.out.println("开始发送POST请求，URL：" + requestUrl);
            response = httpClient.execute(httpPost);

            // 解析响应结果
            int code = response.getStatusLine().getStatusCode();
            System.out.println("响应状态码：" + code);
            System.out.println("响应："+response);

            if(code == 200){
                // ========== 新增：解析响应头并验签（参考加密示例） ==========
                String reslicenseKey = response.getFirstHeader("licenseKey") != null ?
                        response.getFirstHeader("licenseKey").getValue() : "";
                String resappCode = response.getFirstHeader("appCode") != null ?
                        response.getFirstHeader("appCode").getValue() : "";
                String resapiCode = response.getFirstHeader("apiCode") != null ?
                        response.getFirstHeader("apiCode").getValue() : "";
                String serviceResId = response.getFirstHeader("serviceResId") != null ?
                        response.getFirstHeader("serviceResId").getValue() : "";
                String serviceResTime = response.getFirstHeader("serviceResTime") != null ?
                        response.getFirstHeader("serviceResTime").getValue() : "";
                String resSignature = response.getFirstHeader("signature") != null ?
                        response.getFirstHeader("signature").getValue() : "";
                String resStatus = response.getFirstHeader("resStatus") != null ?
                        response.getFirstHeader("resStatus").getValue() : "";
                System.out.println("共享中心状态码：" + resStatus);

                if("00".equals(resStatus)){
                    HttpEntity responseEntity = response.getEntity();
                    String responseBody =null;
                    if (responseEntity != null) {
                        responseBody = EntityUtils.toString(responseEntity, CHARSET);
                        System.out.println("加密的响应报文体：" + responseBody);

                        // ========== 新增：响应验签逻辑 ==========
                        if(!"".equals(resSignature)){
                            String resSignatureStr = licenseKey + appCode + apiCode + serviceResId + serviceResTime + responseBody;
                            String calcResSignature = Sm3Util.sm3bcHex(resSignatureStr.getBytes(CHARSET));
                            if ("".equals(calcResSignature) || calcResSignature == null || !calcResSignature.equals(resSignature)) {
                                System.out.println("响应验签失败：本地计算签名=" + calcResSignature + "，服务端返回签名=" + resSignature);
                                System.out.println("校验签名不通过");
                            } else {
                                System.out.println("响应签名验签成功！");
                                // 解密响应体
                                String destrBody = Sm4Util.decryptEcb(FWDYFMY,responseBody);
                                System.out.println("解密后的响应报文体："+destrBody);
                            }
                        }
                    }

                }else{
                    // 解码响应消息（中文URLEncode编码）
                    String encodedResMessage = response.getFirstHeader("resMessage") != null ?
                            response.getFirstHeader("resMessage").getValue() : "";
                    String resMessage = URLDecoder.decode(encodedResMessage, CHARSET);
                    System.out.println("返回响应说明："+resMessage);
                }
            }

        } catch (Exception e) {
            System.err.println("请求发送失败，异常信息：");
            e.printStackTrace();
        } finally {
            // 释放资源
            try {
                if (response != null) {
                    response.close();
                }
                if (httpClient != null) {
                    httpClient.close();
                }
            } catch (Exception e) {
                e.printStackTrace();
            }
        }
    }

    public static void invokeShare_No_Encrypt(Map<String, String> map, JSONObject paramjson) throws Exception {
        String requestUrl = map.get("requestUrl");
        String licenseKey = map.get("licenseKey");
        String appCode = map.get("appCode");
        String apiCode = map.get("apiCode");
        String serviceReqId = map.get("serviceReqId");
        String serviceReqTime = map.get("serviceReqTime");

        // 声明HTTP相关对象
        CloseableHttpClient httpClient = null;
        CloseableHttpResponse response = null;

        try {
            // 创建HttpClient实例
            httpClient = HttpClients.createDefault();
            // 创建HttpPost请求对象
            HttpPost httpPost = new HttpPost(requestUrl);

            // 设置请求头（使用变量赋值）
            httpPost.setHeader("licenseKey", licenseKey);
            httpPost.setHeader("appCode", appCode);
            httpPost.setHeader("apiCode", apiCode);
            httpPost.setHeader("serviceReqId", serviceReqId);
            httpPost.setHeader("serviceReqTime", serviceReqTime);
            httpPost.setHeader("signature", "");

            // 设置请求体（使用变量）
            StringEntity entity = new StringEntity(paramjson.toString(), ContentType.APPLICATION_JSON);
            httpPost.setEntity(entity);

            // 设置请求超时时间（使用常量变量）
            RequestConfig requestConfig = RequestConfig.custom()
                    .setConnectTimeout(TIMEOUT)        // 连接超时
                    .setSocketTimeout(TIMEOUT)         // 读取超时
                    .setConnectionRequestTimeout(TIMEOUT) // 连接池等待超时
                    .build();
            httpPost.setConfig(requestConfig);

            // 执行请求并打印日志
            System.out.println("开始发送POST请求，URL：" + requestUrl);
            response = httpClient.execute(httpPost);

            // 解析响应结果
            int code = response.getStatusLine().getStatusCode();
            System.out.println("响应状态码：" + code);
            if (code == 200) {
                // 提取响应头中的字段
                String resStatus = response.getFirstHeader("resStatus") != null ?
                        response.getFirstHeader("resStatus").getValue() : "";
                if("00".equals(resStatus)){
                    HttpEntity responseEntity = response.getEntity();
                    response.getHeaders("resMessage");
                    String responseBody =null;
                    if (responseEntity != null) {
                        responseBody = EntityUtils.toString(responseEntity, CHARSET);
                        System.out.println("返回响应的报文体："+responseBody);
                    }
                }else{
                    String resMessage = response.getFirstHeader("resMessage") != null ?
                            response.getFirstHeader("resMessage").getValue() : "";
                    resMessage = URLDecoder.decode(resMessage, "UTF-8");
                    System.out.println("返回响应说明："+resMessage);
                }
            } else {
                System.out.println("请求发送失败" + response);
            }
        } catch (Exception e) {
            System.out.println("请求发送失败，异常信息："+e.getMessage());
            e.printStackTrace();
        } finally {
            // 释放资源
            try {
                if (response != null) {
                    response.close();
                }
                if (httpClient != null) {
                    httpClient.close();
                }
            } catch (Exception e) {
                e.printStackTrace();
            }
        }
    }
}